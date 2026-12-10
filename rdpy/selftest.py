# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
# SPDX-License-Identifier: GPL-3.0-or-later
#
"""
Self test of an installed RdpyManyQt: the compiled decoders are present (unless
--pure) and decode correctly, NumPy works, PyAV (optional) can decode H.264, and
the device redirection, display control, RemoteApp and USB modules load, the whole client stack
imports (also where Python has no socket.AF_UNIX, as on Windows) and the visual effects tables
(connection types, performance flags) are those of FreeRDP.
    python -m rdpy.selftest [--pure]
cibuildwheel runs it after each build (tools/check_wheel.py on desktops; directly
on the iOS simulator and the Android emulator, which cannot see the project folder).
It needs no display, no network and no Qt binding.
"""
from __future__ import absolute_import, division, print_function
from sys import argv as sys_argv, exit, platform, version
from importlib import import_module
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


def run(pure=False):
    """
    @param pure: {bool} the decoders are expected to be pure Python (pure wheel)
    @return: {list[str]} errors (empty: everything works)
    """
    errors = []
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
