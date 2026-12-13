# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Android wheel tests: puts the NDK's libc++_shared.so into a folder that cibuildwheel copies to the emulator
(before-test and test-sources in pyproject.toml).
    python tools/android_libcxx.py [FOLDER]        (default: android-test-libs, relative to the working directory)

The NumPy wheels of the mobile package indexes (Flet's, Chaquopy's) are linked against libc++_shared.so; an Android
app gets it from its packager (Briefcase, Flet, Chaquopy...) which puts it into the APK. The CPython test app that
cibuildwheel runs in the emulator packages only libpython, so "import numpy" fails there with
    dlopen failed: library "libc++_shared.so" not found
rdpy.selftest loads the copy from FOLDER (ctypes, RTLD_GLOBAL) before importing NumPy.

cibuildwheel runs this with the environment of the Android build, where CC is the NDK's clang of the architecture
being tested: the library is in the sysroot of the same toolchain (where cibuildwheel's own repair step finds it).
Never fatal: when the library cannot be found the folder stays empty (cibuildwheel requires it to exist), a warning
is printed and the test goes on and fails as it did before.
"""
from __future__ import absolute_import, division, print_function
from os import environ
from os.path import isfile
from pathlib import Path
from platform import machine
from re import match
from shutil import copyfile
from sys import argv, stderr

LIBRARY = u'libc++_shared.so'
HOST_TRIPLES = {u'x86_64': u'x86_64-linux-android', u'amd64': u'x86_64-linux-android',
                u'aarch64': u'aarch64-linux-android', u'arm64': u'aarch64-linux-android'}


def log(message, level=None):
    """Prints a message, as a GitHub Actions annotation when running there."""
    if level and environ.get(u'GITHUB_ACTIONS') == u'true':
        print(u'::%s::%s' % (level, message), flush=True)
    else:
        print((u'%s: ' % level.upper() if level else u'') + message, file=stderr if level else None, flush=True)


def isElf(path):
    try:
        with open(str(path), u'rb') as f:
            return f.read(4) == b'\x7fELF'
    except OSError:
        return False


def fromCompiler():
    """The library next to the compiler of the Android build environment (CC = <toolchain>/bin/<triple><api>-clang)."""
    cc = environ.get(u'CC', u'').split()
    if not cc:
        return None
    compiler = Path(cc[0])
    found = match(r'(.+?-linux-android(?:eabi)?)\d*-clang', compiler.name)
    if not found:
        return None
    return compiler.parent.parent / u'sysroot' / u'usr' / u'lib' / found.group(1) / LIBRARY


def fromNdk():
    """The library of an installed NDK, for the architecture of this machine (the one the emulator runs)."""
    triple = HOST_TRIPLES.get(machine().lower())
    roots = [Path(environ[name]) for name in (u'ANDROID_NDK_ROOT', u'ANDROID_NDK_HOME', u'ANDROID_NDK_LATEST_HOME')
             if environ.get(name)]
    for sdk in (u'ANDROID_HOME', u'ANDROID_SDK_ROOT'):
        if environ.get(sdk):
            roots += sorted((Path(environ[sdk]) / u'ndk').glob(u'*'), reverse=True)  # newest first
    for root in roots:
        for candidate in sorted(root.glob(u'toolchains/llvm/prebuilt/*/sysroot/usr/lib/%s/%s' % (triple, LIBRARY))):
            return candidate
    return None


def main(args):
    folder = Path(args[0] if args else u'android-test-libs')
    folder.mkdir(parents=True, exist_ok=True)  # test-sources fails when the folder does not exist
    for source in (fromCompiler(), fromNdk()):
        if source is not None and isfile(str(source)) and isElf(source):
            destination = folder / LIBRARY
            copyfile(str(source), str(destination))
            log(u'%s copied from %s to %s' % (LIBRARY, source, destination))
            return 0
    log(u'%s not found (CC=%r): the NumPy of the mobile index cannot be imported in the emulator test'
        % (LIBRARY, environ.get(u'CC')), u'warning')
    return 0


if __name__ == '__main__':
    exit(main(argv[1:]))
