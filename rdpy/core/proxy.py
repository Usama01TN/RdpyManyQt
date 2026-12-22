# coding=utf-8
#
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Connect to an RDP server through SOCKS5 (RFC 1928, 1929) or HTTP CONNECT (RFC 9110).
Only the proxy address is looked up locally. The usual RDP factory builds its stack
once the tunnel is open, with the original server name and the real TCP transport.
"""
from __future__ import absolute_import, division, print_function
from base64 import b64encode
from ipaddress import ip_address
from re import fullmatch, search
from struct import pack
from urllib.parse import unquote, urlsplit

from twisted.internet.address import HostnameAddress
from twisted.internet.protocol import Protocol
from twisted.protocols.policies import WrappingFactory
from twisted.python.failure import Failure


class ProxyError(Exception):
    """The proxy connection failed before the RDP session could start."""


def parseTarget(target):
    """RDP server[:port] on the command line and in the viewer demo. Use [IPv6]:port for IPv6."""
    host, port = target, ''
    if target.startswith('['):
        host, end, rest = target[1:].partition(']')
        if not end or (rest and not rest.startswith(':')):
            raise ValueError(u'Expected [IPv6] or [IPv6]:port')
        port = rest[1:]
    elif target.count(':') == 1:
        host, port = target.split(':')
    if not host:
        raise ValueError(u'Missing RDP server name')
    if port and (len(port) > 5 or not port.isdecimal() or not 1 <= int(port) <= 65535):
        raise ValueError(u'Invalid RDP port')
    return host, int(port or 3389)


def _address(host):
    """Return an IP literal or an ASCII host name safe to put in a CONNECT request."""
    if '%' not in host:
        try:
            return ip_address(host)
        except ValueError:
            pass
    try:
        name = host.encode('idna')
    except UnicodeError:
        raise ValueError(u'Invalid host name') from None
    if len(name) > 255 or not fullmatch(br'[a-zA-Z0-9_.-]+', name):
        raise ValueError(u'Invalid host name')
    return name


class Proxy(object):
    """Proxy settings for one viewer. Never put the URL or the proxy reply in an error message."""

    def __init__(self, url, passwordPrompt=None):
        """
        @param url: {str} socks5://[user:password@]host[:port] or http://[user:password@]host[:port]
        @param passwordPrompt: optional password reader for the command line (user@host)
        """
        try:
            parts = urlsplit(url)
            if (parts.scheme not in ('http', 'socks5') or not parts.hostname or parts.port == 0 or
                    parts.path not in ('', '/') or parts.netloc.endswith(':') or url.count('@') > 1 or
                    search(r'[\x00-\x20\x7f?#]|%(?![0-9A-Fa-f]{2})', url)):
                raise ValueError()
            host = _address(parts.hostname)
            self.host = host.decode('ascii') if isinstance(host, bytes) else str(host)
            self.socks = parts.scheme == 'socks5'
            self.port = parts.port or (1080 if self.socks else 80)
            user = unquote(parts.username or '', errors='strict').encode('utf-8')
            password = unquote(parts.password or '', errors='strict').encode('utf-8')
        except ValueError:
            raise ValueError(u'Expected socks5://[user:password@]host[:port] or '
                             u'http://[user:password@]host[:port]') from None
        self.auth = b''
        if parts.username is None:
            return
        if not user or (not self.socks and b':' in user):
            raise ValueError(u'Invalid proxy user name')
        if parts.password is None:
            if passwordPrompt is None:
                raise ValueError(u'Missing proxy password')
            password = passwordPrompt(u'Proxy password: ').encode('utf-8')
        if self.socks:
            if not (1 <= len(user) <= 255 and 1 <= len(password) <= 255):
                raise ValueError(u'SOCKS5 user name and password must each be 1 to 255 bytes')
            self.auth = b'\x01' + bytes([len(user)]) + user + bytes([len(password)]) + password
        else:
            self.auth = b'Proxy-Authorization: Basic ' + b64encode(user + b':' + password) + b'\r\n'

    def request(self, host, port):
        """CONNECT request. Keep names as names so the proxy can resolve them on its own network."""
        if not 1 <= port <= 65535:
            raise ValueError(u'Invalid RDP port')
        address = _address(host)
        if self.socks:
            if isinstance(address, bytes):
                target = b'\x03' + bytes([len(address)]) + address
            else:
                target = (b'\x01' if address.version == 4 else b'\x04') + address.packed
            return b'\x05\x01\x00' + target + pack('!H', port)
        if not isinstance(address, bytes):
            address = (address.compressed if address.version == 4 else '[%s]' % address).encode('ascii')
        target = b'%s:%d' % (address, port)
        return b'CONNECT %s HTTP/1.1\r\nHost: %s\r\n%s\r\n' % (target, target, self.auth)


class _Tunnel(Protocol):
    """Read the proxy replies, which can arrive in pieces or together with the first server data."""

    def __init__(self, factory):
        self.factory = factory
        self.buffer = bytearray()
        self.rdp = None

    def connectionMade(self):
        factory = self.factory
        self.timer = factory.reactor.callLater(max(0, factory.deadline - factory.reactor.seconds()),
                                               self._fail, u'Proxy handshake timed out')
        if factory.proxy.socks:
            self._read = self._method
            # Offer just the configured method. Never silently skip requested authentication.
            self.transport.write(b'\x05\x01\x02' if factory.proxy.auth else b'\x05\x01\x00')
        else:
            self._read = self._http
            self.transport.write(factory.request)

    def _fail(self, message):
        self.factory.failure = Failure(ProxyError(message))
        self.transport.abortConnection()

    def connectionLost(self, reason):
        if self.timer.active():
            self.timer.cancel()
        if self.rdp is not None:
            self.rdp.connectionLost(reason)
        elif self.factory.failure is None:
            self.factory.failure = Failure(ProxyError(u'Proxy closed the connection during the handshake'))

    def dataReceived(self, data):
        if self.rdp is not None:
            self.rdp.dataReceived(data)
            return
        if self.factory.failure is not None or self.transport.disconnecting:
            return
        self.buffer.extend(data)
        while self.buffer:
            size = self._read()
            if not size:  # incomplete reply or failure
                return
            del self.buffer[:size]
            if self._read is None:
                self.timer.cancel()
                self.rdp = self.factory.wrappedFactory.buildProtocol(self.factory.destination)
                if self.rdp is None:
                    self.transport.loseConnection()
                    return
                # CSSP needs the TCP transport itself for startTLS and the peer certificate.
                self.rdp.makeConnection(self.transport)
                if self.buffer:
                    self.rdp.dataReceived(bytes(self.buffer))
                    self.buffer.clear()
                return

    def _http(self):
        end = self.buffer.find(b'\r\n\r\n')
        if end > 16384 or (end < 0 and len(self.buffer) > 16384):
            return self._fail(u'HTTP proxy response headers too large')
        if end < 0:
            return
        line = self.buffer[:self.buffer.find(b'\r\n')]
        match = fullmatch(br'HTTP/1\.[01] ([0-9]{3})(?: [^\r\n]*)?', line)
        if not match:
            return self._fail(u'Invalid HTTP proxy response')
        status = int(match[1])
        if 100 <= status < 200 and status != 101:
            return end + 4  # informational response, still waiting for the final status
        if status == 407:
            return self._fail(u'HTTP proxy authentication required or refused (407)')
        if not 200 <= status < 300:
            return self._fail(u'HTTP proxy refused CONNECT (%d)' % status)
        self._read = None
        return end + 4

    def _method(self):
        if len(self.buffer) < 2:
            return
        auth = self.factory.proxy.auth
        if self.buffer[:2] != (b'\x05\x02' if auth else b'\x05\x00'):
            return self._fail(u'SOCKS5 proxy refused the authentication method')
        self._read = self._authenticate if auth else self._socks
        self.transport.write(auth or self.factory.request)
        return 2

    def _authenticate(self):
        if len(self.buffer) < 2:
            return
        if self.buffer[:2] != b'\x01\x00':
            return self._fail(u'SOCKS5 proxy authentication failed')
        self._read = self._socks
        self.transport.write(self.factory.request)
        return 2

    def _socks(self):
        if len(self.buffer) < 4:
            return
        version, status, reserved, kind = self.buffer[:4]
        if version != 5 or reserved != 0 or kind not in (1, 3, 4):
            return self._fail(u'Invalid SOCKS5 proxy response')
        if status:
            return self._fail(u'SOCKS5 proxy refused CONNECT (reply %d)' % status)
        # Skip BND.ADDR and BND.PORT, including the length byte for a domain name.
        if kind == 3:
            if len(self.buffer) < 5:
                return
            if not self.buffer[4]:
                return self._fail(u'Invalid SOCKS5 proxy address')
            size = 7 + self.buffer[4]
        else:
            size = 10 if kind == 1 else 22
        if len(self.buffer) >= size:
            self._read = None
            return size


class _ProxyFactory(WrappingFactory):
    """One connector per session. connector.connect() negotiates a fresh tunnel on every retry."""

    def __init__(self, reactor, host, port, factory, timeout, proxy):
        WrappingFactory.__init__(self, factory)
        self.reactor = reactor
        self.timeout = timeout
        self.proxy = proxy
        self.request = proxy.request(host, port)
        self.destination = HostnameAddress(host.encode('idna'), port)

    def startedConnecting(self, connector):
        self.failure = None
        self.deadline = self.reactor.seconds() + self.timeout
        self.wrappedFactory.startedConnecting(connector)

    def buildProtocol(self, addr):
        return _Tunnel(self)

    def clientConnectionFailed(self, connector, reason):
        error = ProxyError(u'Could not connect to proxy: %s' % reason.getErrorMessage())
        self.wrappedFactory.clientConnectionFailed(connector, Failure(error))

    def clientConnectionLost(self, connector, reason):
        # Until CONNECT succeeds the RDP observer does not exist yet.
        if self.failure is not None:
            self.wrappedFactory.clientConnectionFailed(connector, self.failure)
        else:
            self.wrappedFactory.clientConnectionLost(connector, reason)


def connectTCP(reactor, host, port, factory, timeout, proxy=None):
    """Like reactor.connectTCP, with an optional Proxy. A proxy error never retries directly."""
    if proxy is None:
        return reactor.connectTCP(host, port, factory, timeout=timeout)
    tunnel = _ProxyFactory(reactor, host, port, factory, timeout, proxy)
    return reactor.connectTCP(proxy.host, proxy.port, tunnel, timeout=timeout)
