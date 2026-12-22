# coding=utf-8
"""
UI init.
"""
from __future__ import absolute_import, division, print_function
from sys import platform
from os import environ

__version__ = u'3.9.0'  # RdpyManyQt version (Keep in sync with pyproject.toml)

# OpenSSL 3 keeps RC4, DES... in a "legacy" provider that can not be loaded where OpenSSL is linked statically without
# loadable modules: the cryptography wheels of iOS (and, depending on the packager, of Android). cryptography <= 44
# then refuses to be imported at all ("OpenSSL 3.0's legacy provider failed to load. This is a fatal error by
# default"), later releases only warn. The client needs none of the legacy algorithms (RC4 comes from rdpy.core.rc4,
# MD4 and DES from PyCryptodome), so they are not asked for there. This runs before any module imports cryptography or
# pyOpenSSL (every module of the package comes through here); a value set by the application is kept.
if platform in (u'ios', u'android'):
    environ.setdefault(u'CRYPTOGRAPHY_OPENSSL_NO_LEGACY', u'1')
