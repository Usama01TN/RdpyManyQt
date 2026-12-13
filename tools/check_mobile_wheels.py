# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Static check of the iOS and Android wheels: reads the headers of the compiled modules inside them (standard library
only, no tool of the platform needed, so it runs on any runner).
    python tools/check_mobile_wheels.py WHEEL_OR_FOLDER [...]

cibuildwheel can only run the wheels of the machine's own architecture (iOS simulator, Android emulator): the iOS
device wheel can not be run in CI at all, and an arm64 Android emulator can not be accelerated on GitHub's free
runners (no KVM on the arm64 Linux runners, no nested virtualization on the arm64 Macs). This checks what a run
would have shown first, for every mobile wheel, tested or not:
* there is at least one compiled module (a wheel with a platform tag but no binary was built without its C code);
* Android (ELF): the machine of every module is the one of the wheel tag (arm64-v8a, x86_64...), it is 64 bits where the
  ABI is, it links only against the libraries of the system and of Python (anything else must be provided by the app);
  a warning when a 64 bits module is not aligned to 16 KB, which devices with 16 KB pages (Android 15+) require;
* iOS (Mach-O): the CPU of every module is the one of the wheel tag (arm64, x86_64), its platform is the one of the tag
  (device or simulator), and it does not need an iOS newer than the one of the tag.
Errors make the exit code 1; warnings (reported as GitHub annotations when running there) do not.
"""
from __future__ import absolute_import, division, print_function
from os import environ, listdir
from os.path import basename, isdir, join
from re import search
from struct import unpack_from
from sys import argv, exit, stderr
from zipfile import BadZipFile, ZipFile

# ----------------------------------------------------------------------------------------
# ELF (Android)
# ----------------------------------------------------------------------------------------
ELF_MACHINES = {183: u'arm64_v8a', 62: u'x86_64', 40: u'armeabi_v7a', 3: u'x86'}
ABIS_64_BITS = (u'arm64_v8a', u'x86_64')
PT_LOAD, PT_DYNAMIC = 1, 2
DT_NULL, DT_NEEDED, DT_STRTAB = 0, 1, 5
PAGE_16K = 16384
# what every Android process provides, and what an extension module of Python links against
SYSTEM_LIBRARIES = (u'libc.so', u'libm.so', u'libdl.so', u'liblog.so', u'libz.so', u'libandroid.so')


def parseElf(data):
    """
    @param data: {bytes} an ELF file
    @return: {dict} bits, machine (Android ABI name or the number), needed (list of libraries), alignments (of the
             loadable segments)
    @raise ValueError: not an ELF file that this function understands
    """
    if data[:4] != b'\x7fELF' or len(data) < 64:
        raise ValueError(u'not an ELF file')
    if data[4] not in (1, 2) or data[5] not in (1, 2):
        raise ValueError(u'unknown ELF class or byte order')
    bits, e = (32, 64)[data[4] - 1], (u'<', u'>')[data[5] - 1]
    machine = unpack_from(e + u'H', data, 18)[0]
    if bits == 64:
        (phoff,) = unpack_from(e + u'Q', data, 32)
        phentsize, phnum = unpack_from(e + u'HH', data, 54)
    else:
        (phoff,) = unpack_from(e + u'I', data, 28)
        phentsize, phnum = unpack_from(e + u'HH', data, 42)
    loads, dynamic = [], None  # loads: (file offset, virtual address, size in file, alignment)
    for i in range(phnum):
        at = phoff + i * phentsize
        if bits == 64:
            kind, _, offset, vaddr, _, filesz, _, align = unpack_from(e + u'IIQQQQQQ', data, at)
        else:
            kind, offset, vaddr, _, filesz, _, _, align = unpack_from(e + u'IIIIIIII', data, at)
        if kind == PT_LOAD:
            loads.append((offset, vaddr, filesz, align))
        elif kind == PT_DYNAMIC:
            dynamic = (offset, filesz)
    needed, strtab, names = [], None, []
    if dynamic:
        size = 16 if bits == 64 else 8
        for at in range(dynamic[0], dynamic[0] + dynamic[1], size):
            tag, value = unpack_from(e + (u'qQ' if bits == 64 else u'iI'), data, at)
            if tag == DT_NULL:
                break
            if tag == DT_NEEDED:
                needed.append(value)
            elif tag == DT_STRTAB:
                strtab = value
        if strtab is not None:
            base = next((o + strtab - v for o, v, s, _ in loads if v <= strtab < v + s), None)
            for value in needed:
                if base is not None:
                    end = data.index(b'\x00', base + value)
                    names.append(data[base + value:end].decode(u'ascii', u'replace'))
    return {u'bits': bits, u'machine': ELF_MACHINES.get(machine, machine), u'needed': names,
            u'alignments': [align for _, _, _, align in loads]}


def checkElf(name, data, abi):
    """@return: (errors, warnings) for one module of an Android wheel of this ABI"""
    errors, warnings = [], []
    try:
        elf = parseElf(data)
    except Exception as e:  # ValueError, struct.error, OverflowError...: whatever a corrupt file raises
        return [u'%s: not a readable ELF file (%s)' % (name, e)], warnings
    if elf[u'machine'] != abi:
        errors.append(u'%s is built for %s, the wheel is for %s' % (name, elf[u'machine'], abi))
    if (elf[u'bits'] == 64) != (abi in ABIS_64_BITS):
        errors.append(u'%s is a %d bits binary, which %s is not' % (name, elf[u'bits'], abi))
    unexpected = [lib for lib in elf[u'needed']
                  if lib not in SYSTEM_LIBRARIES and not (lib.startswith(u'libpython3') and lib.endswith(u'.so'))]
    if unexpected:
        warnings.append(u'%s needs %s: the app must provide them' % (name, u', '.join(unexpected)))
    if elf[u'bits'] == 64 and any(align % PAGE_16K for align in elf[u'alignments'] if align > 1):
        warnings.append(u'%s is not aligned to 16 KB (segments aligned to %s): it can not be loaded on devices with '
                        u'16 KB pages (Android 15+); link with -Wl,-z,max-page-size=16384 (NDK r28 does)'
                        % (name, u'/'.join(u'%d' % a for a in sorted(set(elf[u'alignments'])))))
    return errors, warnings


# ----------------------------------------------------------------------------------------
# Mach-O (iOS)
# ----------------------------------------------------------------------------------------
MH_MAGIC_64 = 0xFEEDFACF
FAT_MAGIC, FAT_MAGIC_64 = 0xCAFEBABE, 0xCAFEBABF
CPU_TYPES = {0x0100000C: u'arm64', 0x01000007: u'x86_64'}
PLATFORMS = {1: u'macOS', 2: u'iOS', 3: u'tvOS', 4: u'watchOS', 5: u'bridgeOS', 6: u'Mac Catalyst',
             7: u'iOS simulator', 8: u'tvOS simulator', 9: u'watchOS simulator', 10: u'DriverKit'}
LC_BUILD_VERSION, LC_VERSION_MIN_MACOSX, LC_VERSION_MIN_IPHONEOS = 0x32, 0x24, 0x25
LC_VERSION_MIN_TVOS, LC_VERSION_MIN_WATCHOS = 0x2F, 0x30


def parseMachOSlice(data, base):
    magic, cputype, _, _, ncmds = unpack_from(u'<IIIII', data, base)
    if magic != MH_MAGIC_64:
        raise ValueError(u'not a 64 bits little endian Mach-O slice')
    platform = minos = None
    offset = base + 32
    for _ in range(ncmds):
        command, size = unpack_from(u'<II', data, offset)
        if command == LC_BUILD_VERSION:
            platform, minos = unpack_from(u'<II', data, offset + 8)
        elif command in (LC_VERSION_MIN_MACOSX, LC_VERSION_MIN_IPHONEOS, LC_VERSION_MIN_TVOS, LC_VERSION_MIN_WATCHOS):
            (minos,) = unpack_from(u'<I', data, offset + 8)  # no platform: device or simulator is not stated
            platform = {LC_VERSION_MIN_MACOSX: 1, LC_VERSION_MIN_TVOS: 3, LC_VERSION_MIN_WATCHOS: 4}.get(command)
        if size < 8:
            raise ValueError(u'corrupt load command')
        offset += size
    return {u'cpu': CPU_TYPES.get(cputype, cputype), u'platform': platform,
            u'minos': None if minos is None else (minos >> 16, (minos >> 8) & 0xFF)}


def parseMachO(data):
    """
    @param data: {bytes} a Mach-O file (thin, or universal with several slices)
    @return: {list[dict]} for every slice: cpu (name or number), platform (number, None when unknown), minos (tuple)
    @raise ValueError: not a Mach-O file that this function understands
    """
    if len(data) < 32:
        raise ValueError(u'not a Mach-O file')
    (magic,) = unpack_from(u'>I', data, 0)
    if magic in (FAT_MAGIC, FAT_MAGIC_64):
        (count,) = unpack_from(u'>I', data, 4)
        slices = []
        for i in range(count):
            if magic == FAT_MAGIC:
                offset = unpack_from(u'>IIIII', data, 8 + 20 * i)[2]
            else:
                offset = unpack_from(u'>IIQQII', data, 8 + 32 * i)[2]
            slices.append(parseMachOSlice(data, offset))
        return slices
    return [parseMachOSlice(data, 0)]


def checkMachO(name, data, arch, sdk, tag_version):
    """@return: (errors, warnings) for one module of an iOS wheel (arch, sdk 'iphoneos' | 'iphonesimulator')"""
    errors, warnings = [], []
    try:
        slices = parseMachO(data)
    except Exception as e:  # ValueError, struct.error, OverflowError...: whatever a corrupt file raises
        return [u'%s: not a readable Mach-O file (%s)' % (name, e)], warnings
    if len(slices) != 1:
        warnings.append(u'%s is a universal binary with %d slices' % (name, len(slices)))
    wanted = {u'iphoneos': 2, u'iphonesimulator': 7}[sdk]
    for item in slices:
        if item[u'cpu'] != arch:
            errors.append(u'%s is built for %s, the wheel is for %s' % (name, item[u'cpu'], arch))
        if item[u'platform'] is not None and item[u'platform'] != wanted:
            errors.append(u'%s is built for %s, the wheel is for %s' % (
                name, PLATFORMS.get(item[u'platform'], item[u'platform']), PLATFORMS[wanted]))
        if item[u'minos'] is not None and item[u'minos'] > tag_version:
            errors.append(u'%s needs iOS %d.%d or later, the wheel tag says %d.%d' % (
                (name,) + item[u'minos'] + tag_version))
    return errors, warnings


# ----------------------------------------------------------------------------------------
# wheels
# ----------------------------------------------------------------------------------------

def wheelTarget(filename):
    """
    @return: {dict} platform ('ios' | 'android'), arch, and for iOS: sdk, version (major, minor); None for a wheel of
             another platform
    """
    match = search(r'-ios_(\d+)_(\d+)_(arm64|x86_64)_(iphoneos|iphonesimulator)\.whl$', filename)
    if match:
        return {u'platform': u'ios', u'arch': match.group(3), u'sdk': match.group(4),
                u'version': (int(match.group(1)), int(match.group(2)))}
    match = search(r'-android_(\d+)_(arm64_v8a|x86_64|armeabi_v7a|x86)\.whl$', filename)
    if match:
        return {u'platform': u'android', u'arch': match.group(2)}
    return None


def checkWheel(path):
    """
    @param path: {str} a wheel
    @return: (errors, warnings, summary) or None when it is not an iOS / Android wheel
    """
    target = wheelTarget(basename(path))
    if target is None:
        return None
    errors, warnings, modules = [], [], 0
    try:
        with ZipFile(path) as wheel:
            for member in wheel.namelist():
                if not member.endswith(u'.so'):
                    continue
                modules += 1
                data = wheel.read(member)
                try:
                    if target[u'platform'] == u'android':
                        found = checkElf(member, data, target[u'arch'])
                    else:
                        found = checkMachO(member, data, target[u'arch'], target[u'sdk'], target[u'version'])
                except Exception as e:  # a bug here must not hide the other modules
                    found = ([u'%s: the check failed (%r)' % (member, e)], [])
                errors += found[0]
                warnings += found[1]
    except (BadZipFile, OSError) as e:
        return [u'cannot read the wheel: %s' % e], warnings, u'unreadable'
    if not modules:
        errors.append(u'no compiled module (.so) in a platform wheel: it was built without its C code')
    return errors, warnings, u'%d compiled modules checked' % modules


def annotate(level, message):
    if environ.get(u'GITHUB_ACTIONS') == u'true':
        print(u'::%s::%s' % (level, message.replace(u'\n', u' ')), flush=True)
    else:
        print(u'  %s: %s' % (level, message), file=stderr if level == u'error' else None, flush=True)


def wheelsIn(paths):
    for path in paths:
        if isdir(path):
            for name in sorted(listdir(path)):
                if name.endswith(u'.whl'):
                    yield join(path, name)
        else:
            yield path


def main(args):
    if not args:
        print(__doc__)
        return 2
    failed = checked = 0
    for path in wheelsIn(args):
        result = checkWheel(path)
        if result is None:
            continue
        checked += 1
        errors, warnings, summary = result
        print(u'%s: %s%s%s' % (basename(path), summary, u', %d warning(s)' % len(warnings) if warnings else u'',
                               u', %d ERROR(S)' % len(errors) if errors else u''), flush=True)
        for message in errors:
            annotate(u'error', u'%s: %s' % (basename(path), message))
        for message in warnings:
            annotate(u'warning', u'%s: %s' % (basename(path), message))
        failed += bool(errors)
    if not checked:
        print(u'no iOS / Android wheel found')
    return 1 if failed else 0


if __name__ == '__main__':
    exit(main(argv[1:]))
