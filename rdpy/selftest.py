# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Self test of an installed RdpyManyQt: the compiled decoders are present (unless
--pure) and decode correctly, NumPy works, RC4, MD4 and DES work (whatever OpenSSL and PyCryptodome provide), PyAV
(optional) can decode H.264, and
the device redirection, display control, RemoteApp and USB modules load, the whole client stack
imports (also where Python has no socket.AF_UNIX, as on Windows) and the visual effects tables
(connection types, performance flags) are those of FreeRDP. SOCKS5 and HTTP CONNECT use in-memory transports.
    python -m rdpy.selftest [--pure]
cibuildwheel runs it after each build (tools/check_wheel.py on desktops; directly
on the iOS simulator and the Android emulator, which cannot see the project folder).
It needs no display, no network and no Qt binding.
"""
from __future__ import absolute_import, division, print_function
from sys import argv as sys_argv, exit, platform, version
from importlib import import_module
from os.path import isfile, join
from os import getcwd, urandom
from struct import pack

COMPILED = (u'rdpy.core.rle', u'rdpy.protocol.rdp.zgfx', u'rdpy.protocol.rdp.avc',
            u'rdpy.protocol.rdp.rfx_progressive', u'rdpy.protocol.rdp.rlgr1_decode')
DEVICE_MODULES = (u'rdpy.protocol.rdp.channels.rdpdr_printer', u'rdpy.protocol.rdp.channels.rdpdr_serial',
                  u'rdpy.protocol.rdp.channels.rdpdr_parallel', u'rdpy.protocol.rdp.channels.rdpdr_smartcard',
                  u'rdpy.protocol.rdp.channels.disp', u'rdpy.protocol.rdp.channels.rail', u'rdpy.protocol.rdp.channels.urbdrc',
                  u'rdpy.protocol.rdp.channels.urbdrc_libusb')
# the client stack as the viewers load it: rdp imports every channel, sshagent among them
CLIENT_MODULES = (u'rdpy.protocol.rdp.rdp', u'rdpy.protocol.rdp.channels.sshagent', u'rdpy.protocol.rdp.visualeffects')

# FreeRDP freerdp_apply_connection_type (client/common/cmdline.c), by connection type 1 - 7 (modem,
# broadband-low, satellite, broadband-high, wan, lan, autodetect): FreeRDP_DisableWallpaper,
# AllowFontSmoothing, AllowDesktopComposition, DisableFullWindowDrag, DisableMenuAnims, DisableThemes
FREERDP_CONNECTION_TYPES = {
    u'DisableWallpaper': (True, True, True, True, False, False, False),
    u'AllowFontSmoothing': (False, False, False, False, True, True, True),
    u'AllowDesktopComposition': (False, False, True, True, True, True, True),
    u'DisableFullWindowDrag': (True, True, True, True, False, False, False),
    u'DisableMenuAnims': (True, True, True, True, False, False, False),
    u'DisableThemes': (True, False, False, False, False, False, False),
}
# visualeffects effect -> (FreeRDP setting, True when the FreeRDP setting is the opposite)
FREERDP_EFFECTS = {u'wallpaper': (u'DisableWallpaper', True), u'fontSmoothing': (u'AllowFontSmoothing', False),
                   u'desktopComposition': (u'AllowDesktopComposition', False),
                   u'fullWindowDrag': (u'DisableFullWindowDrag', True), u'menuAnimations': (u'DisableMenuAnims', True),
                   u'themes': (u'DisableThemes', True)}


def _preloadAndroidLibraries():
    """
    Android: the wheels of the mobile package indexes need shared libraries that are not Python extension modules:
    NumPy needs libc++_shared.so, PyAV the FFmpeg libraries (libavformat.so...), Pillow libjpeg.so... They are shipped
    by wheels of their own (flet-libcpp-shared, flet-libffmpeg, flet-libjpeg...) as <site-packages>/opt/lib/lib*.so, and
    an app packager (Flet, Briefcase, Chaquopy...) copies them into the APK, where the dynamic linker finds them by
    name. The emulator test app of cibuildwheel does not: "import numpy" fails with
        dlopen failed: library "libc++_shared.so" not found
    so they are loaded here, before the first import that needs one. Once a library has been loaded, the linker uses it
    for every library that needs it by name (its SONAME), so only the order matters: a library whose own dependencies
    are not loaded yet is tried again after the others. A name is loaded once (two copies of libc++ would not share
    their state). tools/android_libcxx.py puts the NDK's libc++_shared.so into android-test-libs (test-sources) for
    the case that no wheel provides it.
    """
    if platform != u'android':
        return
    from glob import glob
    from os.path import basename
    from sys import path as sys_path
    candidates = {}  # SONAME (the file name) -> path; the first one found wins
    for folder in [join(entry, u'opt', u'lib') for entry in sys_path if entry] + [join(getcwd(), u'android-test-libs')]:
        for path in sorted(glob(join(folder, u'lib*.so'))):
            if isfile(path):
                candidates.setdefault(basename(path), path)
    if not candidates:
        return
    try:
        from ctypes import CDLL, RTLD_GLOBAL
    except ImportError as e:  # the libraries are then found, or not, by the linker alone
        print(u'%-36s %s' % (u'native libraries', u'not loaded: %r' % (e,)))
        return
    loaded, pending, errors = [], dict(candidates), {}
    while pending:
        progress = False
        for name in sorted(pending):
            try:
                CDLL(pending[name], mode=RTLD_GLOBAL)
            except OSError as e:
                errors[name] = e
                continue
            loaded.append(name)
            del pending[name]
            progress = True
        if not progress:
            break
    print(u'%-36s %d preloaded: %s' % (u'native libraries', len(loaded), u', '.join(loaded) or u'-'))
    for name in sorted(pending):  # not an error by itself: only a library that something imports matters
        print(u'%-36s %s' % (u'  ' + name, u'not loaded: %s' % (str(errors[name]).splitlines() or [u''])[0][:160]))


def _checkRC4(errors):
    """
    RC4 is used by the RDP standard security, the license exchange, NTLM and Remote Assistance. OpenSSL 3 moved it
    into its legacy provider, missing on some platforms (iOS): rdpy.core.rc4 then uses PyCryptodome or pure Python.
    The implementation in use, and every other one that works here, must give the RC4 test vector and the same
    stream for the same key, in several update() calls (the protocol keeps one cipher for a whole session).
    """
    from rdpy.core import rc4
    name = rc4.backendName()
    print(u'%-36s %s' % (u'rc4', name))
    data, key = urandom(3000), urandom(16)
    pure = rc4.PurePythonRC4(key).update(data)
    if rc4.PurePythonRC4(rc4.TEST_KEY).update(rc4.TEST_PLAINTEXT) != rc4.TEST_CIPHERTEXT:
        errors.append(u'pure Python RC4 fails the test vector')
    for backend, factory in rc4.BACKENDS:
        if not rc4.works(factory):
            if backend == name:
                errors.append(u'RC4 from %s fails the test vector' % backend)
            else:
                print(u'%-36s %s' % (u'  rc4 (%s)' % backend, u'not available here'))
            continue
        cipher = factory(key)
        if cipher.update(data[:1]) + cipher.update(data[1:1000]) + cipher.update(data[1000:]) != pure:
            errors.append(u'RC4 from %s differs from the reference stream' % backend)
    # the helper the protocol modules call
    if rc4.newRC4(key).update(data) != pure:
        errors.append(u'newRC4() differs from the reference stream')


def _checkNtlmCrypto(errors):
    """
    NTLM needs MD4 (the NT hash) and DES (the responses). Both may be missing from OpenSSL 3 (legacy provider) and
    PyCryptodome's native modules can not be loaded on iOS: rdpy.core.md4 / rdpy.core.des then use their pure Python
    code. The one in use and every other one that works here must give the test vectors and the same results.
    """
    from rdpy.core import des, md4
    for module, label in ((md4, u'md4'), (des, u'des')):
        name = module.backendName()
        print(u'%-36s %s' % (label, name))
        for backend, function in module.BACKENDS:
            if not module.works(function):
                if backend == name:
                    errors.append(u'%s from %s fails its test vectors' % (label, backend))
                else:
                    print(u'%-36s %s' % (u'  %s (%s)' % (label, backend), u'not available here'))
    # the same answers whatever the implementation (random data, several blocks / padding lengths)
    for size in (0, 1, 55, 56, 64, 200):
        data = urandom(size)
        want = md4.pureMD4(data)
        for backend, function in md4.BACKENDS:
            if md4.works(function) and function(data) != want:
                errors.append(u'md4 from %s differs from the reference for %d bytes' % (backend, size))
    key, data = urandom(8), urandom(24)
    want = des.pureDES(key, data)
    for backend, function in des.BACKENDS:
        if des.works(function) and function(key, data) != want:
            errors.append(u'des from %s differs from the reference' % backend)
    # what the protocol calls, with the example of MS-NLMP 4.2.2: the NT hash of "Password" and the NTLMv1 response
    # (DESL) to the server challenge 0123456789abcdef
    try:
        from rdpy.protocol.rdp.nla import ntlm
    except Exception as e:  # reported like the other modules
        errors.append(u'rdpy.protocol.rdp.nla.ntlm: %r' % (e,))
        return
    nt = ntlm.MD4(u'Password'.encode(u'utf-16le'))
    if nt != bytes.fromhex(u'a4f49c406510bdcab6824ee7c30fd852'):
        errors.append(u'ntlm.MD4 gives a wrong NT hash')
    if ntlm.DESL(nt, bytes.fromhex(u'0123456789abcdef')) != \
            bytes.fromhex(u'67c43011f30298a2ad35ece64f16331c44bdbed927841f94'):
        errors.append(u'ntlm.DESL gives a wrong NTLMv1 response')


def _checkPyAV(errors):
    """PyAV is optional (H.264): absent is fine, installed but unusable is an error."""
    try:
        from importlib.util import find_spec
        installed = find_spec('av') is not None
    except:
        installed = False
    if not installed:
        print(u'%-36s %s' % (u'av (PyAV, optional)', u'not installed: H.264 off'))
        return
    try:
        from av import __version__, CodecContext
        CodecContext.create('h264', 'r')
        print(u'%-36s %s' % (u'av (PyAV, optional)', u'%s, H.264 decoder OK' % __version__))
    except Exception as e:  # a broken FFmpeg build must fail the check
        errors.append(u'PyAV is installed but cannot decode H.264: %r' % (e,))


def _checkNoUnixSockets(errors):
    """
    Python on Windows has no socket.AF_UNIX: "from socket import AF_UNIX" made the SSH agent channel, and
    with it rdp.py and every viewer, fail to import. The module is loaded again as Windows would have it.
    """
    import socket
    from importlib.util import spec_from_file_location, module_from_spec
    from rdpy.protocol.rdp.channels import sshagent
    saved = getattr(socket, 'AF_UNIX', None)
    try:
        if saved is not None:
            del socket.AF_UNIX
        spec = spec_from_file_location(u'_rdpy_sshagent_without_af_unix', sshagent.__file__)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)
        if module.unixSocketsSupported():
            errors.append(u'sshagent: Unix sockets reported without socket.AF_UNIX')
        try:
            module._AgentConnection(u'/nonexistent/ssh-agent.sock')
            errors.append(u'sshagent: a Unix socket path was opened without socket.AF_UNIX')
        except OSError:
            pass  # refused cleanly: the channel is not offered, the session goes on
    except Exception as e:  # ImportError on Windows before the fix
        errors.append(u'sshagent without socket.AF_UNIX: %r' % (e,))
    finally:
        if saved is not None:
            socket.AF_UNIX = saved


def _checkVisualEffects(errors):
    """Connection types and performance flags: the values, the FreeRDP tables, what the client sends."""
    from rdpy.protocol.rdp import visualeffects as ve
    from rdpy.protocol.rdp.sec import PerfFlag
    from rdpy.protocol.rdp.t125 import gcc
    # visualeffects has no import of the stack (the Qt widget uses it first): its copies must match
    for name in (u'PERF_DISABLE_WALLPAPER', u'PERF_DISABLE_FULLWINDOWDRAG', u'PERF_DISABLE_MENUANIMATIONS',
                 u'PERF_DISABLE_THEMING', u'PERF_DISABLE_CURSOR_SHADOW', u'PERF_DISABLE_CURSORSETTINGS',
                 u'PERF_ENABLE_FONT_SMOOTHING', u'PERF_ENABLE_DESKTOP_COMPOSITION'):
        if getattr(ve, name) != getattr(PerfFlag, name):
            errors.append(u'visualeffects.%s differs from sec.PerfFlag' % name)
    for name in (u'INVALID', u'MODEM', u'BROADBAND_LOW', u'SATELLITE', u'BROADBAND_HIGH', u'WAN', u'LAN',
                 u'AUTODETECT'):
        if getattr(ve, u'CONNECTION_TYPE_' + name) != getattr(gcc.ConnectionType, u'CONNECTION_TYPE_' + name):
            errors.append(u'visualeffects.CONNECTION_TYPE_%s differs from gcc.ConnectionType' % name)
    # the presets are FreeRDP's
    for connectionType in range(1, 8):
        for effect, (setting, opposite) in FREERDP_EFFECTS.items():
            want = FREERDP_CONNECTION_TYPES[setting][connectionType - 1] != opposite
            if ve.CONNECTION_TYPE_PRESETS[connectionType][effect] != want:
                errors.append(u'connection type %d: %s should be %s' % (connectionType, effect, want))
    # flags <-> effects, for the 256 combinations
    for bits in range(256):
        effects = ve.VisualEffects()
        for index, name in enumerate(ve.EFFECTS):
            effects.set(name, bool(bits >> index & 1))
        again = ve.VisualEffects.fromFlags(effects.flags())
        if any(again.get(name) != effects.get(name) for name in ve.EFFECTS):
            errors.append(u'performance flags 0x%08x do not give the effects back' % effects.flags())
            break
    # what the client sends: nothing chosen = the settings it always had, nothing marked as valid;
    # modem = every effect off, with the connection type valid
    from rdpy.protocol.rdp.rdp import RDPClientController
    default = (PerfFlag.PERF_DISABLE_WALLPAPER | PerfFlag.PERF_DISABLE_MENUANIMATIONS |
               PerfFlag.PERF_DISABLE_CURSOR_SHADOW | PerfFlag.PERF_DISABLE_FULLWINDOWDRAG |
               PerfFlag.PERF_ENABLE_FONT_SMOOTHING | PerfFlag.PERF_ENABLE_DESKTOP_COMPOSITION)
    valid = gcc.CapabilityFlags.RNS_UD_CS_VALID_CONNECTION_TYPE
    controller = RDPClientController()
    core = controller._mcsLayer._clientSettings.getBlock(gcc.MessageType.CS_CORE)
    # an observer that never calls setPerformanceSession gets the stack's own defaults
    if core.connectionType.value != 0 or core.earlyCapabilityFlags.value & valid:
        errors.append(u'a connection type nobody chose must not be sent as valid (new controller)')
    controller.setPerformanceSession()
    if controller._secLayer._info.extendedInfo.performanceFlags.value != default:
        errors.append(u'default performance flags are not the usual ones')
    if core.connectionType.value != 0 or core.earlyCapabilityFlags.value & valid:
        errors.append(u'a connection type nobody chose must not be sent as valid')
    controller.setConnectionType(u'modem')
    if core.connectionType.value != ve.CONNECTION_TYPE_MODEM or not core.earlyCapabilityFlags.value & valid:
        errors.append(u'the modem connection type is not sent')
    if controller.getPerformanceFlags() != (PerfFlag.PERF_DISABLE_WALLPAPER | PerfFlag.PERF_DISABLE_FULLWINDOWDRAG |
                                            PerfFlag.PERF_DISABLE_MENUANIMATIONS | PerfFlag.PERF_DISABLE_THEMING |
                                            PerfFlag.PERF_DISABLE_CURSOR_SHADOW):
        errors.append(u'modem performance flags: 0x%08x' % controller.getPerformanceFlags())


def _checkProxy(errors):
    """Exercise both handshakes with split replies, without a socket, a Qt binding or a running reactor."""
    from rdpy.core.proxy import Proxy, connectTCP, parseTarget
    from twisted.internet.protocol import ClientFactory, Protocol
    from twisted.internet.testing import MemoryReactorClock, StringTransport

    class Client(Protocol):
        def connectionMade(self):
            self.transport.write(b'RDP')

        def dataReceived(self, data):
            self.transport.write(data)

    class Factory(ClientFactory):
        protocol = Client

        def clientConnectionFailed(self, connector, reason):
            failures.append(reason.getErrorMessage())

    def start(url, host='server'):
        connector = connectTCP(clock, host, 3389, factory, 5, Proxy(url))
        address, port, wrapper, timeout, _ = clock.tcpClients[-1]
        if (address, port, timeout) != ('proxy', 1234, 5):
            errors.append(u'wrong proxy connection')
        protocol = wrapper.buildProtocol(None)
        transport = StringTransport()
        protocol.makeConnection(transport)
        return protocol, transport, connector

    if parseTarget('server') != ('server', 3389) or parseTarget('[::1]:3390') != ('::1', 3390):
        errors.append(u'wrong RDP host or port')
    clock, factory, failures = MemoryReactorClock(), Factory(), []
    connectTCP(clock, 'server', 3389, factory, 5)
    if clock.tcpClients[-1][:4] != ('server', 3389, factory, 5):
        errors.append(u'direct connection changed')

    tunnel, tcp, _ = start('socks5://u:p%40ss@proxy:1234')
    if tcp.value() != b'\x05\x01\x02':
        errors.append(u'wrong SOCKS5 authentication offer')
    tcp.clear()
    tunnel.dataReceived(b'\x05')
    tunnel.dataReceived(b'\x02')
    if tcp.value() != b'\x01\x01u\x04p@ss':
        errors.append(u'wrong SOCKS5 authentication request')
    tcp.clear()
    tunnel.dataReceived(b'\x01\x00')
    if tcp.value() != b'\x05\x01\x00\x03\x06server\x0d\x3d':
        errors.append(u'SOCKS5 did not send the server name and port')
    tcp.clear()
    tunnel.dataReceived(b'\x05\x00\x00\x03\x03abc\x00')
    if tcp.value():
        errors.append(u'RDP started before the SOCKS5 reply was complete')
    tunnel.dataReceived(b'\x50first')
    tunnel.dataReceived(b'second')
    if tcp.value() != b'RDPfirstsecond':
        errors.append(u'SOCKS5 lost server data')

    tunnel, tcp, _ = start('http://u:p@proxy:1234', '::1')
    if tcp.value() != (b'CONNECT [::1]:3389 HTTP/1.1\r\nHost: [::1]:3389\r\n'
                       b'Proxy-Authorization: Basic dTpw\r\n\r\n'):
        errors.append(u'wrong HTTP CONNECT request')
    tcp.clear()
    tunnel.dataReceived(b'HTTP/1.1 200 OK\r\n\r')
    if tcp.value():
        errors.append(u'RDP started before the HTTP headers were complete')
    tunnel.dataReceived(b'\nfirst')
    if tcp.value() != b'RDPfirst' or clock.getDelayedCalls():
        errors.append(u'HTTP CONNECT lost server data or a proxy timer is still running')

    for url, reply, expected in (('http://proxy:1234', b'HTTP/1.1 407 error\r\n\r\n', '407'),
                                 ('socks5://proxy:1234', b'\x05\xff', 'method'),
                                 ('socks5://proxy:1234', None, 'timed out')):
        tunnel, tcp, connector = start(url)
        tcp.clear()
        if reply is None:
            clock.advance(5)
        else:
            tunnel.dataReceived(reply)
        tunnel.connectionLost(None)
        tunnel.factory.clientConnectionLost(connector, None)
        if not tcp.disconnecting or tcp.value() or not failures or expected not in failures.pop():
            errors.append(u'proxy failure did not stop the connection: %s' % expected)

    for url in ('socks5://', 'http://proxy:0', 'http://proxy/path', 'ftp://user:secret@proxy'):
        try:
            Proxy(url)
            errors.append(u'invalid proxy URL accepted')
        except ValueError as e:
            if 'secret' in str(e):
                errors.append(u'proxy password in error message')


def run(pure=False):
    """
    @param pure: {bool} the decoders are expected to be pure Python (pure wheel)
    @return: {list[str]} errors (empty: everything works)
    """
    errors = []
    _preloadAndroidLibraries()
    from numpy import __version__ as np___version__, uint8, zeros
    print(u'%-36s %s' % (u'numpy', np___version__))
    for name in COMPILED:
        mod = import_module(name)
        path = getattr(mod, '__file__', '') or ''
        compiled = not path.endswith('.py')
        print(u'%-36s %s' % (name, 'compiled' if compiled else 'pure Python'))
        if compiled == pure:
            errors.append(u'%s: expected %s' % (name, 'pure Python' if pure else 'a compiled module'))
    # planar bitmap: rows 0, 10, 20 (decoder keeps the encoded order)
    from rdpy.core import rle
    plane = bytes([0x40, 0, 0, 0, 0]) + bytes([0x13, 20]) * 2
    out = rle.bitmap_decompress4(bytes([0x30]) + plane * 3, 4, 3)
    if [out[r * 16] for r in range(3)] != [0, 10, 20]:
        errors.append(u'rle.bitmap_decompress4 returned wrong pixels')
    # zgfx: uncompressed single segment
    from rdpy.protocol.rdp import zgfx
    data = zgfx.ZgfxDecompressor().decompress_segment(b'\x04hello')
    if bytes(data) != b'hello':
        errors.append(u'zgfx returned %r' % (data,))
    # progressive RFX: a region block with no tile decodes without touching the surface
    from rdpy.protocol.rdp import rfx_progressive
    surf = zeros(64 * 64 * 4, uint8)
    body = pack('<BHBBBHI', 64, 0, 0, 0, 0, 0, 0)  # tileSize numRects numQuant numProgQuant flags numTiles tileDataSize
    block = pack('<HI', 0xCCC4, 6 + len(body)) + body
    rects = rfx_progressive.RfxProgressiveDecoder().decode(block, surf, 64, 64)
    if surf.any():
        errors.append(u'rfx_progressive wrote pixels for an empty region (%r)' % (rects,))
    _checkRC4(errors)
    _checkNtlmCrypto(errors)
    _checkPyAV(errors)
    # device / channel modules: importable without their optional packages
    for name in DEVICE_MODULES:
        try:
            import_module(name)
        except Exception as e:  # a broken module must fail the check
            errors.append(u'%s: %r' % (name, e))
    # the client stack (every channel) and the SSH agent channel without socket.AF_UNIX (Windows)
    for name in CLIENT_MODULES:
        try:
            import_module(name)
        except Exception as e:  # a broken module must fail the check
            errors.append(u'%s: %r' % (name, e))
    if not errors:
        _checkNoUnixSockets(errors)
        _checkVisualEffects(errors)
        _checkProxy(errors)
    if not errors:
        from rdpy.protocol.rdp.channels import rdpdr_smartcard
        if len(rdpdr_smartcard.IOCTL_NAMES) != 48:
            errors.append(u'smart card IOCTL table incomplete')
    return errors


def main(argv=None):
    argv = sys_argv[1:] if argv is None else argv
    print(u'RdpyManyQt self test, Python %s on %s' % (version.split()[0], platform))
    errors = run('--pure' in argv)
    if errors:
        print(u'FAILED:\n  ' + u'\n  '.join(errors))
        return 1
    print(u'OK')
    return 0


if __name__ == '__main__':
    exit(main())
