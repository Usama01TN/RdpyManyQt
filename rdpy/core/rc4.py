# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
RC4 (ARC4) stream cipher, for the RDP standard security layer, the license exchange, NTLM sealing and the
Remote Assistance password stub.

OpenSSL 3 moved RC4 into its "legacy" provider, and that provider is not available everywhere: the
cryptography wheels for iOS (OpenSSL linked statically, no loadable modules), possibly Android, an OpenSSL
configured without it... There "Cipher(ARC4(key), mode=None)" fails (cryptography <= 44 does not even import:
"OpenSSL 3.0's legacy provider failed to load"). newRC4(key) uses the first of

    1. cryptography (OpenSSL: the fastest),
    2. PyCryptodome (a dependency of the project: it already provides MD4 and DES for NTLM),
    3. a pure Python implementation (several MB/s, but it works everywhere)

that really encrypts a known test vector; the choice is made once, at the first use.
The objects it returns have the interface of cryptography's encryptor: update(data) and finalize().
"""
from __future__ import absolute_import, division, print_function
from binascii import unhexlify
from rdpy.core import log

# RFC 6229, 40-bit key 0102030405, offset 0: the first 16 bytes of the key stream (= RC4 of 16 zero bytes). A key size
# that every implementation accepts: cryptography only takes 40, 56, 64, 80, 128, 160, 192 and 256 bits.
TEST_KEY = unhexlify(b'0102030405')
TEST_PLAINTEXT = b'\x00' * 16
TEST_CIPHERTEXT = unhexlify(b'b2396305f03dc027ccc3524a0a1118a8')


class PurePythonRC4(object):
    """
    RC4 in pure Python: no dependency, any key length from 1 to 256 bytes, and the same results as OpenSSL.
    """

    def __init__(self, key):
        """
        @param key: {bytes} key (1 - 256 bytes)
        """
        key = bytes(key)
        if not 1 <= len(key) <= 256:
            raise ValueError(u'RC4 key size must be between 1 and 256 bytes, not %d' % len(key))
        state, j, size = list(range(256)), 0, len(key)
        for i in range(256):
            j = (j + state[i] + key[i % size]) & 0xFF
            state[i], state[j] = state[j], state[i]
        self._state = state
        self._i = self._j = 0

    def update(self, data):
        """
        @param data: {bytes} plaintext (or ciphertext: RC4 is symmetric)
        @return: {bytes} the next len(data) bytes of the key stream XORed with data
        """
        state, i, j = self._state, self._i, self._j
        out = bytearray(len(data))
        for position, byte in enumerate(data):
            i = (i + 1) & 0xFF
            si = state[i]
            j = (j + si) & 0xFF
            sj = state[j]
            state[i] = sj
            state[j] = si
            out[position] = byte ^ state[(si + sj) & 0xFF]
        self._i, self._j = i, j
        return bytes(out)

    def finalize(self):
        """
        @return: {bytes} nothing: a stream cipher has no final block
        """
        return b''


class _CryptographyRC4(object):
    """RC4 of cryptography (OpenSSL 3: legacy provider)."""

    def __init__(self, key):
        from cryptography.hazmat.primitives.ciphers import Cipher
        try:
            from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4
        except ImportError:  # cryptography < 43
            from cryptography.hazmat.primitives.ciphers.algorithms import ARC4
        self._encryptor = Cipher(ARC4(bytes(key)), mode=None).encryptor()

    def update(self, data):
        return self._encryptor.update(data)

    def finalize(self):
        return self._encryptor.finalize()


class _CryptodomeRC4(object):
    """RC4 of PyCryptodome (its own C code, not OpenSSL)."""

    def __init__(self, key):
        from Crypto.Cipher import ARC4
        self._cipher = ARC4.new(bytes(key))  # ValueError for a key shorter than 5 bytes

    def update(self, data):
        return self._cipher.encrypt(bytes(data))

    def finalize(self):
        return b''


BACKENDS = ((u'cryptography', _CryptographyRC4), (u'PyCryptodome', _CryptodomeRC4),
            (u'pure Python', PurePythonRC4))
_selected = None  # (name, class)


def works(factory):
    """
    @param factory: {callable} key -> RC4 object
    @return: {bool} it encrypts the test vector (RFC 6229) correctly
    """
    try:
        return factory(TEST_KEY).update(TEST_PLAINTEXT) == TEST_CIPHERTEXT
    except Exception:  # UnsupportedAlgorithm, ImportError, RuntimeError (no legacy provider)...
        return False


def select():
    """
    @return: {tuple} (name, class) of the RC4 implementation in use (chosen at the first call)
    """
    global _selected
    if _selected is None:
        for name, factory in BACKENDS:
            if works(factory):
                _selected = (name, factory)
                break
        else:  # the pure Python one has no way to fail
            raise RuntimeError(u'no RC4 implementation works')
        if name != BACKENDS[0][0]:
            log.info(u'RC4 from %s (cryptography has no RC4 here: OpenSSL legacy provider not available)' % name)
        else:
            log.debug(u'RC4 from %s' % name)
    return _selected


def backendName():
    """
    @return: {str} name of the RC4 implementation in use
    """
    return select()[0]


def newRC4(key):
    """
    @param key: {bytes} RC4 key
    @return: {object} stream cipher; update(data) encrypts or decrypts the next bytes
    """
    factory = select()[1]
    try:
        return factory(key)
    except ValueError:  # a key size this implementation refuses (cryptography: 6, 9... bytes; PyCryptodome: < 5)
        return PurePythonRC4(key)
