# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Checks an installed RdpyManyQt wheel (run by cibuildwheel after each build, or by hand):
the compiled decoders are present (unless --pure) and decode correctly, NumPy and PyAV
(when installed) work. The checks are in the package (rdpy/selftest.py), so the iOS
simulator and the Android emulator run them as "python -m rdpy.selftest".
    python tools/check_wheel.py [--pure] [--install-av [--require-av]]
--install-av   installs PyAV (the optional "h264" extra) into the environment being tested, from a
               binary wheel only, so that the H.264 decoder is checked too instead of reported as
               "not installed: H.264 off". PyAV publishes wheels for Windows x86-64 / ARM64, Linux
               and macOS (CPython 3.11 - 3.15) but none for 32-bit Windows: where pip finds no wheel
               this prints a warning and the check goes on without H.264 (the wheel is still kept).
--require-av   with --install-av: a missing PyAV fails the check instead (for a platform that must
               have it).
"""
from __future__ import absolute_import, division, print_function
from os.path import abspath, dirname
from subprocess import call
from sys import argv, executable, exit, path
from importlib import invalidate_caches
from importlib.util import find_spec
from os import curdir, environ


def log(message, level=None):
    """Prints a message, as a GitHub Actions annotation when running there."""
    if level and environ.get(u'GITHUB_ACTIONS') == u'true':
        print(u'::%s::%s' % (level, message), flush=True)
    else:
        print((u'%s: ' % level.upper() if level else u'') + message, flush=True)


def installPyAV():
    """
    Installs PyAV (pip, binary wheels only: an sdist needs FFmpeg's development files and a long build).
    @return: {bool} PyAV can be imported afterwards
    """
    if find_spec(u'av') is not None:
        print(u'PyAV (av) is already installed', flush=True)
        return True
    print(u'Installing PyAV (av) for the H.264 checks...', flush=True)
    code = call([executable, u'-m', u'pip', u'install', u'--only-binary=:all:', u'--disable-pip-version-check',
                 u'--retries', u'5', u'--timeout', u'60', u'av'])
    invalidate_caches()  # the interpreter has listed site-packages before pip added av
    if code != 0 or find_spec(u'av') is None:
        log(u'PyAV (av) could not be installed from a wheel for this Python / platform: the H.264 decoder is '
            u'not checked (pip exit code %d)' % code, u'warning')
        return False
    return True


if __name__ == '__main__':
    # tools/ is sys.path[0]: keep it out (tools/build.py would shadow the "build" package)
    HERE = dirname(abspath(__file__))
    path[:] = [p for p in path if abspath(p or curdir) != HERE]
    args = argv[1:]
    install, require = u'--install-av' in args, u'--require-av' in args
    args = [arg for arg in args if arg not in (u'--install-av', u'--require-av')]
    # before rdpy is imported: its H.264 module logs "PyAV (av) not installed" at import time
    if install and not installPyAV() and require:
        exit(u'PyAV (av) is required (--require-av) but is not installed')
    from rdpy import selftest

    exit(selftest.main(args))
