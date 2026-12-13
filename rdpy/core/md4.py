# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
MD4 (RFC 1320), for the NTLM password hash (NT hash = MD4 of the UTF-16LE password).

MD4 is not available everywhere: OpenSSL 3 moved it into its "legacy" provider (hashlib.new('md4') raises
ValueError without it) and the native modules of PyCryptodome can not be loaded on iOS (they are ctypes-loaded
libraries that the app packager has turned into frameworks). md4(data) uses the first of

    1. PyCryptodome,
    2. hashlib (OpenSSL),
    3. a pure Python implementation (plenty fast for a password and a few messages)

that gives the RFC 1320 test vectors; the choice is made once, at the first use.
"""
from __future__ import absolute_import, division, print_function
from binascii import unhexlify
from hashlib import new as hashlib_new
from struct import pack, unpack
from rdpy.core import log

# RFC 1320 appendix A.5 test suite
TEST_VECTORS = ((b'', unhexlify(b'31d6cfe0d16ae931b73c59d7e0c089c0')),
                (b'a', unhexlify(b'bde52cb31de33e46245e05fbdbd6fb24')),
                (b'abc', unhexlify(b'a448017aaf21d8525fc10ae87aa6729d')),
                (b'message digest', unhexlify(b'd9130a8164549fe818874806e1c7014b')),
                (b'abcdefghijklmnopqrstuvwxyz', unhexlify(b'd79e1c308aa5bbcdeea8ed63df412da9')))
MASK = 0xFFFFFFFF
ROUND2_ORDER = (0, 4, 8, 12, 1, 5, 9, 13, 2, 6, 10, 14, 3, 7, 11, 15)
ROUND3_ORDER = (0, 8, 4, 12, 2, 10, 6, 14, 1, 9, 5, 13, 3, 11, 7, 15)


def rotateLeft(value, count):
    """@return: {int} 32 bits value rotated left"""
    return ((value << count) | (value >> (32 - count))) & MASK


def pureMD4(data):
    """
    @param data: {bytes} input
    @return: {bytes} MD4 digest (16 bytes), computed in pure Python
    """
    data = bytes(data)
    length = len(data)
    message = data + b'\x80' + b'\x00' * ((55 - length) % 64) + pack('<Q', (length * 8) & 0xFFFFFFFFFFFFFFFF)
    a, b, c, d = 0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476
    for offset in range(0, len(message), 64):
        x = unpack('<16I', message[offset:offset + 64])
        aa, bb, cc, dd = a, b, c, d
        # round 1: F(x, y, z) = xy | ~xz. After each step the roles rotate: (a, b, c, d) = (d, new a, b, c)
        for i in range(16):
            a = rotateLeft((a + ((b & c) | (~b & MASK & d)) + x[i]) & MASK, (3, 7, 11, 19)[i & 3])
            a, b, c, d = d, a, b, c
        # round 2: G(x, y, z) = xy | xz | yz
        for i in range(16):
            a = rotateLeft((a + ((b & c) | (b & d) | (c & d)) + x[ROUND2_ORDER[i]] + 0x5A827999) & MASK,
                           (3, 5, 9, 13)[i & 3])
            a, b, c, d = d, a, b, c
        # round 3: H(x, y, z) = x ^ y ^ z
        for i in range(16):
            a = rotateLeft((a + (b ^ c ^ d) + x[ROUND3_ORDER[i]] + 0x6ED9EBA1) & MASK, (3, 9, 11, 15)[i & 3])
            a, b, c, d = d, a, b, c
        a, b, c, d = (a + aa) & MASK, (b + bb) & MASK, (c + cc) & MASK, (d + dd) & MASK
    return pack('<4I', a, b, c, d)


def cryptodomeMD4(data):
    from Crypto.Hash import MD4
    return MD4.new(bytes(data)).digest()


def hashlibMD4(data):
    return hashlib_new('md4', bytes(data)).digest()


BACKENDS = ((u'PyCryptodome', cryptodomeMD4), (u'hashlib', hashlibMD4), (u'pure Python', pureMD4))
_selected = None  # (name, function)


def works(function):
    """
    @param function: {callable} data -> 16 bytes digest
    @return: {bool} it gives the RFC 1320 test vectors
    """
    try:
        return all(function(message) == digest for message, digest in TEST_VECTORS)
    except Exception:  # OSError (native module can not be loaded), ValueError (no md4 in OpenSSL), ImportError...
        return False


def select():
    """
    @return: {tuple} (name, function) of the MD4 implementation in use (chosen at the first call)
    """
    global _selected
    if _selected is None:
        for name, function in BACKENDS:
            if works(function):
                _selected = (name, function)
                break
        else:  # the pure Python one has no way to fail
            raise RuntimeError(u'no MD4 implementation works')
        if name != BACKENDS[0][0]:
            log.info(u'MD4 from %s (PyCryptodome has no usable MD4 here)' % name)
        else:
            log.debug(u'MD4 from %s' % name)
    return _selected


def backendName():
    """
    @return: {str} name of the MD4 implementation in use
    """
    return select()[0]


def md4(data):
    """
    @param data: {bytes} input
    @return: {bytes} MD4 digest (16 bytes)
    """
    return select()[1](data)
