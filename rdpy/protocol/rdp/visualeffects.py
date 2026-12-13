# coding=utf-8
#
# Copyright (c) 2026 UsamaTN <ininou.oussematn@gmail.com>
#
# This file is part of RdpyManyQt (a fork of rdpyqt / rdpy).
#
# rdpy is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
#
"""
RDP visual effects: the "Experience" tab of mstsc and the network / performance settings of
FreeRDP (FreeRDP_ConnectionType, FreeRDP_DisableWallpaper, FreeRDP_AllowFontSmoothing,
FreeRDP_AllowDesktopComposition, FreeRDP_DisableFullWindowDrag, FreeRDP_DisableMenuAnims,
FreeRDP_DisableThemes, and the cursor flags of MS-RDPBCGR 2.2.1.11.1.1.1).

Two things leave the client:
- the connection type, one byte of the Client Core Data (MS-RDPBCGR 2.2.1.3.2) that the server
  may use to tune its own user interface; only valid (RNS_UD_CS_VALID_CONNECTION_TYPE) when it is
  not 0;
- the performance flags, a bit field of the Extended Info Packet (MS-RDPBCGR 2.2.1.11.1.1.1) that
  tells the server which visual features to leave out: wallpaper, window contents while dragging,
  menu animations, themes, cursor shadow / blinking, or to turn on: font smoothing (ClearType) and
  desktop composition (Aero).

The tables are those of FreeRDP (client/common/cmdline.c freerdp_apply_connection_type,
libfreerdp/common/settings.c freerdp_performance_flags_make / _split), so the same options give
the same session. In this module an effect is named by what it shows (True = shown / used), where
FreeRDP names most of them by what they disable:
    wallpaper           not FreeRDP_DisableWallpaper           (FreeRDP +wallpaper)
    fontSmoothing       FreeRDP_AllowFontSmoothing             (+fonts)
    desktopComposition  FreeRDP_AllowDesktopComposition        (+aero)
    fullWindowDrag      not FreeRDP_DisableFullWindowDrag      (+window-drag)
    menuAnimations      not FreeRDP_DisableMenuAnims           (+menu-anims)
    themes              not FreeRDP_DisableThemes              (+themes)
    cursorShadow        not PERF_DISABLE_CURSOR_SHADOW         (no FreeRDP switch)
    cursorBlinking      not PERF_DISABLE_CURSORSETTINGS        (no FreeRDP switch)
Pure Python, no imports from the RDP stack: no Qt, no Twisted, no network. The Qt widget uses it before
the Twisted reactor is chosen, which a heavier import (sec, gcc) could spoil. The constants are those of
sec.PerfFlag and gcc.ConnectionType; rdpy.selftest checks that they are equal.
"""
from __future__ import absolute_import, division, print_function

# MS-RDPBCGR 2.2.1.11.1.1.1 performanceFlags (sec.PerfFlag)
PERF_DISABLE_WALLPAPER = 0x00000001
PERF_DISABLE_FULLWINDOWDRAG = 0x00000002
PERF_DISABLE_MENUANIMATIONS = 0x00000004
PERF_DISABLE_THEMING = 0x00000008
PERF_DISABLE_CURSOR_SHADOW = 0x00000020
PERF_DISABLE_CURSORSETTINGS = 0x00000040  # cursor blinking
PERF_ENABLE_FONT_SMOOTHING = 0x00000080
PERF_ENABLE_DESKTOP_COMPOSITION = 0x00000100
# MS-RDPBCGR 2.2.1.3.2 connectionType (gcc.ConnectionType, FreeRDP CONNECTION_TYPE_*):
# 0 is "unknown" and is not sent as valid
CONNECTION_TYPE_INVALID = 0x00
CONNECTION_TYPE_MODEM = 0x01
CONNECTION_TYPE_BROADBAND_LOW = 0x02
CONNECTION_TYPE_SATELLITE = 0x03
CONNECTION_TYPE_BROADBAND_HIGH = 0x04
CONNECTION_TYPE_WAN = 0x05
CONNECTION_TYPE_LAN = 0x06
CONNECTION_TYPE_AUTODETECT = 0x07
# canonical names (FreeRDP /network: values) by connection type
CONNECTION_TYPE_NAMES = {
    CONNECTION_TYPE_INVALID: u'invalid',
    CONNECTION_TYPE_MODEM: u'modem',
    CONNECTION_TYPE_BROADBAND_LOW: u'broadband-low',
    CONNECTION_TYPE_SATELLITE: u'satellite',
    CONNECTION_TYPE_BROADBAND_HIGH: u'broadband-high',
    CONNECTION_TYPE_WAN: u'wan',
    CONNECTION_TYPE_LAN: u'lan',
    CONNECTION_TYPE_AUTODETECT: u'autodetect',
}
# what mstsc and FreeRDP also accept
_CONNECTION_TYPE_ALIASES = {u'broadband': CONNECTION_TYPE_BROADBAND_HIGH, u'auto': CONNECTION_TYPE_AUTODETECT,
                            u'detect': CONNECTION_TYPE_AUTODETECT, u'none': CONNECTION_TYPE_INVALID,
                            u'default': CONNECTION_TYPE_INVALID}
_CONNECTION_TYPES = dict((name, value) for value, name in CONNECTION_TYPE_NAMES.items())
_CONNECTION_TYPES.update(_CONNECTION_TYPE_ALIASES)
# every effect, in the order of the mstsc Experience tab
EFFECTS = (u'wallpaper', u'fontSmoothing', u'desktopComposition', u'fullWindowDrag', u'menuAnimations', u'themes',
           u'cursorShadow', u'cursorBlinking')
# FreeRDP switch names (+wallpaper, -fonts...) and the property names an effect is also known by
_EFFECT_ALIASES = {
    u'fonts': u'fontSmoothing', u'font-smoothing': u'fontSmoothing', u'aero': u'desktopComposition',
    u'desktop-composition': u'desktopComposition', u'window-drag': u'fullWindowDrag',
    u'full-window-drag': u'fullWindowDrag', u'menu-anims': u'menuAnimations',
    u'menu-animations': u'menuAnimations', u'cursor-shadow': u'cursorShadow', u'cursor-blinking': u'cursorBlinking',
    u'cursor-blink': u'cursorBlinking',
}
# effect -> (performance flag, True when the flag turns the effect OFF)
_FLAGS = {
    u'wallpaper': (PERF_DISABLE_WALLPAPER, True),
    u'fontSmoothing': (PERF_ENABLE_FONT_SMOOTHING, False),
    u'desktopComposition': (PERF_ENABLE_DESKTOP_COMPOSITION, False),
    u'fullWindowDrag': (PERF_DISABLE_FULLWINDOWDRAG, True),
    u'menuAnimations': (PERF_DISABLE_MENUANIMATIONS, True),
    u'themes': (PERF_DISABLE_THEMING, True),
    u'cursorShadow': (PERF_DISABLE_CURSOR_SHADOW, True),
    u'cursorBlinking': (PERF_DISABLE_CURSORSETTINGS, True),
}


def _preset(wallpaper, fontSmoothing, desktopComposition, fullWindowDrag, menuAnimations, themes):
    return {u'wallpaper': wallpaper, u'fontSmoothing': fontSmoothing, u'desktopComposition': desktopComposition,
            u'fullWindowDrag': fullWindowDrag, u'menuAnimations': menuAnimations, u'themes': themes}


# FreeRDP freerdp_apply_connection_type(): the six effects of a connection type (the cursor
# ones are not part of it). Columns: wallpaper, font smoothing, desktop composition, full window
# drag, menu animations, themes.
CONNECTION_TYPE_PRESETS = {
    CONNECTION_TYPE_MODEM: _preset(False, False, False, False, False, False),
    CONNECTION_TYPE_BROADBAND_LOW: _preset(False, False, False, False, False, True),
    CONNECTION_TYPE_SATELLITE: _preset(False, False, True, False, False, True),
    CONNECTION_TYPE_BROADBAND_HIGH: _preset(False, False, True, False, False, True),
    CONNECTION_TYPE_WAN: _preset(True, True, True, True, True, True),
    CONNECTION_TYPE_LAN: _preset(True, True, True, True, True, True),
    CONNECTION_TYPE_AUTODETECT: _preset(True, True, True, True, True, True),
}
# What a session has when nothing is chosen: the settings RdpyManyQt always used (no wallpaper,
# no menu animations, no cursor shadow, window contents not shown while dragging, ClearType and
# desktop composition on)
DEFAULT_EFFECTS = {
    u'wallpaper': False, u'fontSmoothing': True, u'desktopComposition': True, u'fullWindowDrag': False,
    u'menuAnimations': False, u'themes': True, u'cursorShadow': False, u'cursorBlinking': True,
}
# RemoteApp sessions (MS-RDPERP): no wallpaper, and the server moves the windows with their contents
REMOTE_APP_EFFECTS = {u'wallpaper': False, u'fullWindowDrag': True}


def parseConnectionType(value):
    """
    @param value: {int | str} 0 - 7, or a name: invalid, modem, broadband-low, satellite,
    broadband-high (broadband), wan, lan, autodetect (auto, detect); case and - _ space free
    @return: {int} CONNECTION_TYPE_*
    @raise ValueError: not a connection type
    """
    if isinstance(value, bool):
        raise ValueError(u'%r is not a connection type' % (value,))
    if hasattr(value, 'strip'):
        key = value.strip().lower().replace(u'_', u'-').replace(u' ', u'-')
        if key in _CONNECTION_TYPES:
            return _CONNECTION_TYPES[key]
        try:
            value = int(key)
        except ValueError:
            raise ValueError(u'%r is not a connection type (modem, broadband-low, satellite, broadband-high, '
                             u'wan, lan, autodetect or 0 - 7)' % (value,))
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValueError(u'%r is not a connection type' % (value,))
    if number not in CONNECTION_TYPE_NAMES:
        raise ValueError(u'connection type %d is not between 0 and 7' % number)
    return number


def connectionTypeName(connectionType):
    """
    @return: {str} the FreeRDP name of a connection type (modem, broadband-high, lan...)
    """
    return CONNECTION_TYPE_NAMES[parseConnectionType(connectionType)]


def parseEffect(name):
    """
    @param name: {str} an effect: wallpaper, fontSmoothing, desktopComposition, fullWindowDrag, menuAnimations,
    themes, cursorShadow, cursorBlinking, or a FreeRDP switch name (fonts, aero, window-drag, menu-anims)
    @return: {str} the effect name of EFFECTS
    @raise ValueError: unknown effect
    """
    key = name.strip() if hasattr(name, 'strip') else name
    if key in _FLAGS:
        return key
    lowered = (key.lower() if hasattr(key, 'lower') else key)
    for effect in EFFECTS:
        if effect.lower() == lowered:
            return effect
    lowered = lowered.replace(u'_', u'-') if hasattr(lowered, 'replace') else lowered
    if lowered in _EFFECT_ALIASES:
        return _EFFECT_ALIASES[lowered]
    raise ValueError(u'%r is not a visual effect (%s)' % (name, u', '.join(EFFECTS)))


class VisualEffects(object):
    """
    @summary: The connection type and the visual effects of a session.
    Same order as FreeRDP's /network and +wallpaper / -wallpaper... options: setConnectionType()
    sets the six effects of that connection type (FreeRDP freerdp_set_connection_type), then
    set() changes single effects; the last call on an effect wins.
    """

    def __init__(self):
        self._connectionType = CONNECTION_TYPE_INVALID
        self._values = dict(DEFAULT_EFFECTS)
        # effects chosen one by one: a RemoteApp session leaves those alone
        self._explicit = set()

    # ------------------------------------------------------------------
    # connection type
    # ------------------------------------------------------------------

    def getConnectionType(self):
        """
        @return: {int} CONNECTION_TYPE_* (0: not chosen, not sent to the server)
        """
        return self._connectionType

    def setConnectionType(self, connectionType):
        """
        @summary: FreeRDP freerdp_set_connection_type: remember the type and set the wallpaper, font
        smoothing, desktop composition, window drag, menu animations and themes it stands for.
        The invalid type (0) only clears the type: the effects stay as they are.
        @param connectionType: {int | str} see parseConnectionType
        @raise ValueError: not a connection type
        """
        connectionType = parseConnectionType(connectionType)
        self._connectionType = connectionType
        preset = CONNECTION_TYPE_PRESETS.get(connectionType)
        if preset is not None:
            self._values.update(preset)
            self._explicit.difference_update(preset)

    # ------------------------------------------------------------------
    # effects
    # ------------------------------------------------------------------

    def get(self, name):
        """
        @return: {bool} the effect, as chosen (a RemoteApp session may differ: see effective)
        """
        return self._values[parseEffect(name)]

    def set(self, name, enabled):
        """
        @param name: {str} see parseEffect  @param enabled: {bool} show / use the effect
        """
        name = parseEffect(name)
        self._values[name] = bool(enabled)
        self._explicit.add(name)

    def isExplicit(self, name):
        """
        @return: {bool} the effect was chosen by set() (and not by the connection type or the defaults)
        """
        return parseEffect(name) in self._explicit

    def effective(self, name, remoteApp=False):
        """
        @param remoteApp: {bool} RemoteApp session: no wallpaper and window contents shown while the
        server moves a window, unless the effect was chosen with set()
        @return: {bool} what the session gets
        """
        name = parseEffect(name)
        if remoteApp and name in REMOTE_APP_EFFECTS and name not in self._explicit:
            return REMOTE_APP_EFFECTS[name]
        return self._values[name]

    def asDict(self, remoteApp=False):
        """
        @return: {dict} every effect by name, as the session gets them
        """
        return dict((name, self.effective(name, remoteApp)) for name in EFFECTS)

    # ------------------------------------------------------------------
    # performance flags
    # ------------------------------------------------------------------

    def flags(self, remoteApp=False):
        """
        @summary: freerdp_performance_flags_make: the performanceFlags of the Extended Info Packet
        @return: {int} PerfFlag bits
        """
        value = 0
        for name in EFFECTS:
            flag, disables = _FLAGS[name]
            if self.effective(name, remoteApp) != disables:
                value |= flag
        return value

    def setFlags(self, flags):
        """
        @summary: freerdp_performance_flags_split: take every effect from a performanceFlags value
        (an .rdp file, a saved session...)
        @param flags: {int} PerfFlag bits
        """
        for name in EFFECTS:
            flag, disables = _FLAGS[name]
            present = bool(flags & flag)
            self.set(name, (not present) if disables else present)

    @classmethod
    def fromFlags(cls, flags, connectionType=CONNECTION_TYPE_INVALID):
        """@return: {VisualEffects} with the effects of a performanceFlags value"""
        effects = cls()
        effects.setConnectionType(connectionType)
        effects.setFlags(flags)
        return effects

    # ------------------------------------------------------------------

    def copy(self):
        """
        @return: {VisualEffects} an independent copy
        """
        other = VisualEffects()
        other._connectionType = self._connectionType
        other._values = dict(self._values)
        other._explicit = set(self._explicit)
        return other

    def describe(self, remoteApp=False):
        """@return: {dict} what a session report shows: connection type and effects as on / off"""
        report = {
            u'connectionType': CONNECTION_TYPE_NAMES[self._connectionType] if self._connectionType else u'not set'
        }
        for name in EFFECTS:
            report[name] = self.effective(name, remoteApp)
        return report

    def __eq__(self, other):
        return isinstance(other, VisualEffects) and self._connectionType == other._connectionType and \
            self._values == other._values and self._explicit == other._explicit

    def __ne__(self, other):
        return not self.__eq__(other)

    __hash__ = None

    def __repr__(self):
        return u'VisualEffects(%s)' % u', '.join(
            [u'connectionType=%s' % CONNECTION_TYPE_NAMES[self._connectionType]] +
            [u'%s=%s' % (name, self._values[name]) for name in EFFECTS])
