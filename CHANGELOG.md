# RdpyManyQt changelog

RdpyManyQt 3.1.3 (2026) - by UsamaTN <ininou.oussematn@gmail.com>, forked from rdpyqt 2.1.6.

## SOCKS5 and HTTP CONNECT proxies (3.9.0)

- `rdpyqt --proxy URL`, the `proxy` property of `RdpViewerWidget` and the Proxy field of the demo
  connect through a SOCKS5 or HTTP CONNECT proxy. The default is still a direct connection.
- Both support a proxy user name and password (Basic for HTTP). With `user@host`, `rdpyqt`
  prompts for the proxy password separately from the RDP password.
- The Twisted connector includes the proxy handshake in the TCP connection timeout and opens
  a new tunnel on each reconnect. The proxy resolves the server name and the client checks
  the certificate against the RDP server. No extra package is needed.
- `rdpy.selftest` checks the direct connection, both proxy protocols, authentication, split
  replies, connection failures and timeouts without opening a socket.

## AVC and drdynvc channel changes & fixes (3.8.1):
- AVC444 follows rdpyqt (commit b1d6e68, "Unify AVC444 decoder state"): `AvcDecoder` no longer creates an
  auxiliary decoder for the second stream. The chroma stream of an LC=0 frame and the LC=2 chroma updates are
  decoded with the same codec context as the luma stream, so both stay on one H.264 reference sequence
  (`_dec2`, `_prime_aux_decoder` and `_get_aux_decoder` are gone, `_advance_auxiliary_sequence` replaces them,
  in `avc.py` and `avc.pyx`). An LC=0 frame whose luma cannot be decoded still advances the sequence with its
  chroma stream (it returns `None` as before). LC=2 no longer waits for a primed auxiliary decoder: it returns the
  `b""` sentinel only when there is no cached luma, the luma is stale or the chroma frame is not decodable.
  `flush()`, `request_keyframe()` and `close()` act on one decoder and a hard reset calls `on_hard_reset` once.
  The RDPGFX layer (`channels/drdynvc.py`) drops what only existed for the second decoder: the LC=2 arrival time,
  the "aux decoder stuck" reconnect timer and the halved reconnect timeout while LC=2 frames arrive. Recovery
  after a hard reset is `_AVC_RECONNECT_TIMEOUT` and the soft reset limit, as for AVC420.
- Not taken from that rdpyqt commit: the pointer scaling of `qt6.py` (`scalePointerCoords`). `QRemoteDesktop.toRemote()`
  already maps widget to remote coordinates (smart sizing, aspect ratio, centring) before
  `sendMouseMoveCoords()` is called, so a second scaling would shift the pointer.

## Visual effects, Windows start-up fixes (3.8.0):

- Mobile wheel tests: more of them run. cibuildwheel only tests the architecture of the machine ("Skipping tests on
  non-native simulator architecture", "Skipping tests for arm64_v8a, as the build machine only supports x86_64"), so
  the iOS wheels are now built by two jobs, each testing what it builds: Apple Silicon (device wheel, arm64
  simulator) and a new job on an Intel Mac (`macos-15-intel`, `CIBW_ARCHS_IOS` per job) for the x86_64 simulator,
  which was never tested. An arm64 Android emulator can not run on GitHub's hosted runners (no KVM on the arm64
  Linux runners, no nested virtualization on the arm64 Macs), so the arm64-v8a and iOS device wheels cannot be
  executed anywhere in CI: the new `tools/check_mobile_wheels.py` checks the binaries of every mobile wheel instead
  (CPU, iOS platform and minimum version, Android 16 KB alignment, presence of compiled modules).
  `tools/cibw.py` now says why each wheel is not tested and prints the versions pip resolved for each Python version
  and architecture (cryptography 43.0.1 for 3.13, 48.0.0 for 3.14, from Flet's index).
- iOS: the wheel test failed on `import rdpy.protocol.rdp.rdp`, twice, for the same reason: what OpenSSL 3 and
  PyCryptodome provide natively is not available on iOS. First "OpenSSL 3.0's legacy provider failed to load": the
  cryptography wheels of iOS cannot load that provider (OpenSSL is static, no loadable modules) and cryptography <= 44
  treats this as fatal; `import rdpy` now sets `CRYPTOGRAPHY_OPENSSL_NO_LEGACY=1` on iOS and Android (an application's
  own value is kept). Then "Cannot load native module 'Crypto.Cipher._raw_des'": the native modules of PyCryptodome
  are ctypes-loaded libraries that the iOS test app has turned into frameworks (`.fwork` pointer files), and
  PyCryptodome cannot load them. RC4, MD4 and DES, the only algorithms of this kind the client needs, no longer depend
  on either: `rdpy/core/rc4.py` (`newRC4`: standard security, licensing, NTLM sealing, Remote Assistance),
  `rdpy/core/md4.py` (`md4`: the NT hash) and `rdpy/core/des.py` (`desEncrypt`: the NTLM responses) take the first
  implementation that gives the test vectors (cryptography or PyCryptodome or hashlib, else pure Python; the results
  are byte-identical, checked against the RFC 6229, RFC 1320, FIPS 46 and MS-NLMP vectors). PyCryptodome is now an
  optional accelerator. The self test checks every available implementation, and it now gets as far as the visual
  effects and smart card checks that a failing import used to skip.
- Android: the wheel test failed on `import numpy` ("library libc++_shared.so not found") and then, with NumPy
  fixed, on PyAV ("library libavformat.so not found"). The wheels of Flet's index depend on wheels that ship shared
  libraries (flet-libcpp-shared, flet-libffmpeg, flet-libjpeg...) as `<site-packages>/opt/lib/lib*.so`; an app
  packager copies them into the APK, where the linker finds them by name, but the emulator test app of cibuildwheel
  does not. `rdpy.selftest` now loads them first (ctypes, `RTLD_GLOBAL`, each name once, a library whose own
  dependencies are not loaded yet is retried after the others). `tools/android_libcxx.py` (cibuildwheel `before-test`)
  also copies the NDK's `libc++_shared.so` into `android-test-libs/` (`test-sources`) for the case that no wheel
  provides it; when the NDK has none, the helper only warns.
- Wheel builds: PyAV (`av`, the `h264` extra) is now installed into the test environment of every desktop wheel
  and of the pure-Python wheel (`tools/check_wheel.py --install-av`, binary wheels only), so the self test checks
  the H.264 decoder instead of printing "av (PyAV, optional) not installed: H.264 off" and "PyAV (av) not
  installed; H.264/AVC codec support disabled". PyAV has no wheel for 32-bit Windows: there the check only
  warns (`--require-av` makes a missing PyAV an error). The wheels themselves are unchanged: PyAV stays optional.
- Visual effects as in FreeRDP (`rdpy/protocol/rdp/visualeffects.py`): `--network TYPE`
  (`FreeRDP_ConnectionType`: modem, broadband-low, satellite, broadband-high, wan, lan, autodetect, 0 - 7) sets
  the wallpaper, font smoothing, desktop composition, full window drag, menu animations and themes of that
  connection type with FreeRDP's own table (`freerdp_apply_connection_type`); `--wallpaper`, `--fonts`, `--aero`,
  `--window-drag`, `--menu-anims`, `--themes` (and `--no-...`) change one each, and so do `--cursor-shadow` and
  `--cursor-blinking`. The performance flags are built as `freerdp_performance_flags_make` does (and read back
  as `_split`). `RDPClientController.setConnectionType()` / `setVisualEffect()` and the eight `setWallpaper()`...
  setters, `RdpViewerWidget` `connectionType` and the properties `wallpaper`, `fontSmoothing`,
  `desktopComposition`, `fullWindowDrag`, `menuAnimations`, `themes`, `cursorShadow`, `cursorBlinking`, a
  connection type list in the demo window, a "Visual effects" section in the session report.
- The settings are no longer overwritten: `setPerformanceSession()` (called last by the Qt observer) used to
  set a fixed flag set; it now sends the chosen effects. With no option the flags are exactly the previous ones
  (no wallpaper, window drag, menu animations or cursor shadow; font smoothing, desktop composition, themes on;
  RemoteApp: no wallpaper, window contents shown while dragging, unless chosen).
- The Desktop Composition capability of the Confirm Active PDU follows the desktop composition setting, as
  FreeRDP's `compDeskSupportLevel` follows `FreeRDP_AllowDesktopComposition` (it always said "supported").
- The connection type is sent only when one is chosen: the Client Core Data used to set
  `RNS_UD_CS_VALID_CONNECTION_TYPE` with connectionType 0 (and `mcs` reset the value to 0 on connect); FreeRDP
  sets the flag only for a non-zero type. `gcc.ConnectionType.CONNECTION_TYPE_INVALID` added.
- Fixed: Python on Windows has no `socket.AF_UNIX`, so `from socket import AF_UNIX` in the SSH agent channel
  raised `ImportError` and, as `rdp.py` imports every channel, nothing could start. The module now looks
  `AF_UNIX` up with `getattr`, never fails to import, and on Windows a Unix socket `SSH_AUTH_SOCK` (Git for
  Windows, MSYS2, Cygwin, WSL) falls back to the OpenSSH agent pipe; a clear message is logged when the agent is
  unreachable (is the "OpenSSH Authentication Agent" service running?). The socket is also closed when connecting
  fails.
- Fixed: `rdpyqt` imported `rdpy.ui.qt` (which imports the Twisted reactor) before installing the Qt reactor, so
  the command failed with `ReactorAlreadyInstalledError` once it got that far; the QApplication and the Qt
  reactor are now set up first, as the comment in the file always said.
- `python -m rdpy.selftest` now imports the whole client stack, loads the SSH agent channel without
  `socket.AF_UNIX` (as on Windows), and checks the connection type and performance flag tables against FreeRDP's,
  so the wheel builds on every platform catch both kinds of regression.

## Channels folder (3.7.0):

- The 29 virtual channel modules moved to `rdpy/protocol/rdp/channels/` (like FreeRDP's
  `channels/`): cliprdr, rdpsnd, rdpdr (+ drive, printer, serial, parallel, smart card), rail,
  drdynvc, remdesk, encomsp, rdp2tcp, audin, disp, urbdrc, ainput, sshagent, rdpecam, echo,
  location, rdpei, geometry, video, rdpewa, tsmf and their helpers. The core (rdp, sec, lic,
  tpkt, x224, t125, nla, pdu), the codecs and audio_out stay in `rdpy/protocol/rdp/`.
- The former names still work (`import rdpy.protocol.rdp.cliprdr`,
  `from rdpy.protocol.rdp import rdpsnd`): an import alias gives the same module objects (Python 2 and 3).

## FreeRDP channel tsmf (3.6.0):

- Multimedia redirection (MS-RDPEV, "TSMF"): Windows Media Player / DirectShow / Media Foundation
  playback decoded here with PyAV instead of FreeRDP's FFmpeg backend: FreeRDP's messages and
  replies, media type parsing (WAVEFORMATEX, VIDEOINFOHEADER(2), MPEG1/2 video info,
  MFVIDEOFORMAT), its codec set (VC-1, WMV3, MPEG-2, H.264 / AVC1 with the avcC from
  MPEG2VIDEOINFO, WMA v2 / Pro, MP3, MP2, AAC, AC-3), per-stream playback and ack threads,
  end-of-stream notification; video drawn at the player geometry within its visible rectangles,
  audio on the local output with the stream volume. `--multimedia`, RdpViewerWidget
  `multimediaRedirection`.

## rdpewa aligned with FreeRDP (3.5.1):

- makeCredential / getAssertion sent with the parameters FreeRDP sets on libfido2 (first algorithm,
  no extensions, rk / up / uv options) and answered with the fields FreeRDP returns.
- PIN fallback only on UV_BLOCKED / UV_INVALID; built-in UV through a pinUvAuthToken on CTAP 2.1
  keys (libfido2 permissions); touch-to-select with several keys (30 s); "Touch the security key"
  notification with Cancel; credential list as FreeRDP (keys with a PIN skipped).
- Kept on purpose: the server's Cancel stops the key operation (FreeRDP ignores it).

## FreeRDP channel rdpewa (3.5.0):

- WebAuthn redirection (MS-RDPEWA, "WebAuthN_Channel"): passkey / security key sign-ins in the
  session use the FIDO2 keys of this computer through python-fido2 (USB HID): API version 4,
  authenticator list, UVPAA, cancel; makeCredential / getAssertion relayed to the key on a worker
  thread with FreeRDP's PIN order (built-in UV first, PIN dialog otherwise); FreeRDP's response
  format and errors. `--webauthn`, RdpViewerWidget `webAuthn`, extra `webauthn` (pip).
- The GUI invoker created from a worker thread now runs its calls in the GUI thread.

## FreeRDP channels (3.4.0):

- video (MS-RDPEVOR, Video Optimized Remoting): videos playing in the session arrive as H.264,
  decoded with PyAV on a worker thread, shown at their time where the video window is, scaled to
  the presentation size; latest due frame shown, older dropped, frame rate feedback every second
  as FreeRDP; `--video` (enables geometry), RdpViewerWidget `videoRedirection`.
- geometry (MS-RDPEGT): video window positions and regions; `--geometry`.
- encomsp (MS-RDPEMSC): multiparty channel; with Remote Assistance it requests the control of
  the novice's desktop once (FreeRDP RemoteAssistanceRequestControl); `--encomsp`,
  `--no-request-control`, Shift+right-click > Request control / View only,
  RdpViewerWidget.requestRemoteControl().

## FreeRDP channels (3.3.0):

- rdpei (MS-RDPEI): multi-touch (64 contacts) and pen (pressure, rotation, tilt, eraser, barrel)
  from Qt touch and tablet events, FreeRDP encodings and contact state machine; `--multitouch`,
  RdpViewerWidget `multitouch`. Without the channel Qt keeps turning them into mouse events.
- location (MS-RDPEL): the position given with `--location LAT,LON[,ALT]` (or Qt Positioning with
  `--location auto`), FOUR_BYTE_FLOAT / SIGNED_INTEGER encodings identical to FreeRDP's;
  RdpViewerWidget `location`.
- echo (MS-RDPEECO): `--echo`, RdpViewerWidget `echoChannel`.
- rdp2tcp static channel: TCP forwarding with the rdp2tcp tool, `--rdp2tcp COMMAND`,
  RdpViewerWidget `rdp2tcpCommand`.

## FreeRDP channels (3.2.0):

- ainput (FreeRDP::Advanced::Input): while a FreeRDP based server opens it, mouse and wheel
  events go through it (32-bit coordinates, relative motion, wheel x 0x10000), as FreeRDP's
  client; `--no-advanced-input`, RdpViewerWidget `advancedInput`.
- sshagent (SSHAGENT): the local ssh-agent (SSH_AUTH_SOCK, or the Windows OpenSSH pipe) is
  forwarded to the session; `--ssh-agent`, `sshAgent`.
- remdesk (Remote Assistance, expert side): `.msrcincident` invitations (RCTICKET and
  encrypted LHTICKET), expert authentication for protocol 1.1 / 1.2, Remote Assistance Client
  Info; `--assistance FILE --assistance-password PASS`, RdpViewerWidget.setRemoteAssistance().
- rdpecam (MS-RDPECAM camera redirection): Qt Multimedia cameras (Qt 5 / 6), H.264 (PyAV
  libx264 or another H.264 encoder) or MJPEG samples, one per Sample Request;
  `--camera`, `--camera-device NAME`, `--camera-test`, `cameraRedirection` / `cameraDevice`.

## Display:

- FreeRDP-style RDPGFX presentation: decoders write into surfaces, invalid areas are shown once
  per frame; one H.264 decoder per surface; AVC region rects in surface coordinates.
- Graphics decoded on a worker thread, in order; real queue depth in frame acknowledgements.
- Fixes: partly covered updates no longer skipped, edge-of-surface copies clipped, upside-down
  planar tiles, uninitialised window buffer; GIL released in the Cython decoders.
- Upstream rdpyqt b94c7b1 (zgfx, bitmap bounds, reconnect drain) applied.

- Legacy mode (colour depth below 32 bits): NSCodec / uncompressed surface bits decoded in
  arrival order on one worker thread (the Twisted thread pool decoded them out of order,
  leaving stale black blocks), frames acknowledged after their bitmaps.
- 15 / 16 / 24 bpp bitmaps: new interleaved RLE decoder (rdpy/core/interleaved.py), a port
  of FreeRDP's RLEDECOMPRESS, identical to FreeRDP's own decoder on 6,000+ random and
  encoder-made streams and on real server tiles. The old decoders drew about 3 % of the
  bitmaps wrongly and raised on others ("bytearray index out of range", "bytes length not a
  multiple of item size"), which dropped the whole update: black blocks. A bad rectangle
  no longer drops the other rectangles of an update.
- Legacy mode black blocks: the client announced DstBlt / PatBlt / ScrBlt drawing orders but
  never drew ORDERS updates, so Windows' fills and screen copies were lost. No order is
  announced any more: the server sends bitmap updates, which are decoded.
- Surface bits: the 24-byte TS_COMPRESSED_BITMAP_HEADER_EX is not part of bitmapDataLength (it was subtracted, cutting
  every bitmap and misparsing the following commands: black
  64x64 blocks below 32 bits); uncompressed surface bits flipped and converted from
  15/16/24/32 bpp like FreeRDP gdi_surface_bits.

## Audio:

- Playback on a dedicated Qt audio thread (Qt5 and Qt6, any ManyQt binding), latency-bounded
  jitter buffer, format conversion, playback latency reported in Wave Confirm.
- Microphone redirection (MS-RDPEAI, `--microphone`).

## Clipboard and drives:

- File copy / paste in both directions; `--clipboard off|text|files`.
- Drive redirection (rdpdr) with the Copilot review fixes (path confinement, symlinks,
  resource limits, locks, rename/delete semantics).

## Connection:

- Security options following FreeRDP rdpSettings: `--sec`, `--sec-nla/tls/rdp`, `--security max|compat`,
  certificate check `--cert ignore|tofu|deny` with known_hosts.
- `--connect-timeout`, `--timeout`, TCP keep-alive; FreeRDP-style clean disconnect; protocol errors
  end the session cleanly; standard RDP security fixes (experimental).
- Clean exit for every path: window close, Ctrl+C / SIGTERM / SIGHUP, QApplication.quit(),
  desktop logout, viewer window close / deletion - sessions always disconnect properly.
- Logon events: login screen, desktop reached, logon errors (`--on-login-screen`, `--on-desktop`,
  `--on-logon-error`, Qt signals).

## Logging:

- No "AVC: native YUV->BGRA load error: [WinError 2]" warning on Windows: the optional
  run-time compiled colour helper is only tried when a C compiler exists (swscale is used
  otherwise); its temporary source file is always removed.
- Closing the window ends the process at once (sessions already disconnected); one
  "disconnected" line instead of a failure dump; the version and the rdpy folder in use are
  printed at start (rdpyqt log, RdpViewer demo).
- Library default log level WARNING (no protocol trace in applications embedding the client);
  rdpyqt uses INFO; `RDPY_LOG_LEVEL=DEBUG` turns the trace on.

## Tools:

- The remote desktop is always centred in the widget, also at 1:1 (smart sizing off): the frame
  buffer keeps the remote resolution (it no longer takes the widget size, which drew the desktop
  in the top left corner of a larger viewer); the mouse follows the offset.
- Smart sizing (mstsc smart sizing, FreeRDP /smart-sizing): the remote desktop is scaled to cover
  the whole window (no black bars, as mstsc / FreeRDP), resizing does not reconnect;
  `--keep-aspect` / Keep aspect ratio letterboxes instead; mouse
  mapped back to remote coordinates. `--smart-sizing`, `--stretch`, Shift+right-click menu,
  RdpViewerWidget `smartSizing` / `keepAspectRatio`. The pointer is scaled with its hot spot,
  server-side resolution changes are followed, scaled repaints are seam-free, embedded widgets
  and HiDPI displays are handled.
- Session report (`--info`, `--json`), screenshots, Shift+right-click menu, drag & drop,
  disconnect dialog with Reconnect, `--bpp`, `--gfx`, `--shell`.
- RdpViewerWidget (embeddable widget) and its Qt Designer plugin; logo and banner. Nested IntEnum
  enumerations registered with Qt; every feature as a property (colour depth, AVC444, drives,
  keyboard layout / type, security preset, audio latency, shell, timeouts...).
- File transfer events: clipboard upload / download started, progress, finished; shared-drive
  files read / written (callbacks, Qt signals, `--on-transfer-start`, `--on-transfer-done`).

## Device redirection (FreeRDP printer, serial, parallel and smartcard channels):

- Printers (MS-RDPEPC): `--printer NAME[,DRIVER][,default]`, `--printers` / `--printer '*'`
  (every local printer), `--printer file:FOLDER` (saves PDF files). CUPS (Linux, macOS, BSD)
  or the Windows spooler; "MS Publisher Imagesetter" (PostScript) by default, "Microsoft
  Print to PDF" on macOS 14+; the printer configuration cached by the server is kept and sent
  back; `onPrintJob` / `printJob` / `--on-print` for every document.
- Serial ports (MS-RDPESP): `--serial COM1=/dev/ttyUSB0[,Serial|SerCx|SerCx2][,permissive]`,
  also pyserial URLs. Serial.sys emulation on pyserial: line settings, flow control, modem
  lines, break, XON / XOFF, Windows read / write timeouts, WaitCommEvent masks, purge,
  status, properties and statistics; reads, writes and waits on their own threads, cancelled
  by close / purge / channel reset.
- Parallel ports (MS-RDPESP): `--parallel LPT1=/dev/usb/lp0`.
- Smart cards (MS-RDPESC): `--smartcard`, `--smartcard-filter`. Every SCARD_IOCTL with its NDR
  encoding, on PC/SC through pyscard, with winpr's pcsc-lite conversions (protocols, card
  states, error and control codes) and emulations (card cache, transmit count, reader name
  attributes, device type); per-context threads, status-change waits on their own PC/SC
  context, private contexts per card, abandoned BeginTransaction handling and the Windows
  5-second idle transaction reset.
- RdpViewerWidget properties `printers`, `serialPorts`, `parallelPorts`, `smartcardEnabled`,
  `smartcardFilter`; controller `addPrinter()`, `addAllPrinters()`, `addPrintToFolder()`,
  `addSerialPort()`, `addParallelPort()`, `addSmartcard()`; the session report lists them.
- Extras: `rdpymanyqt[serial]` (pyserial), `rdpymanyqt[smartcard]` (pyscard).

## Display control, RemoteApp and USB redirection (FreeRDP disp, rail and urbdrc channels):

- Dynamic channel plugins: `DrdynvcLayer.addListener(name, factory)` (FreeRDP CreateListener),
  several openings of a name, client-side close (DYNVC_CLOSE), writes from any thread.
- Display control (MS-RDPEDISP): resizing the window changes the remote resolution without
  reconnecting (monitor layouts at most every 500 ms, even width, 200 - 8192, server area
  limit); the session takes the window size when the channel opens; `--no-dynamic-resolution`,
  `--scale-desktop`, `--scale-device`; RdpViewerWidget `dynamicResolution`. The desktop size of
  a Demand Active PDU is confirmed and reported (deactivation-reactivation resizes).
- RemoteApp (MS-RDPERP): `--app` (FreeRDP `/app` syntax), `--app-cmd`, `--app-workdir`,
  `--app-hidef`; the rail channel (handshake, client status, system parameters, execute,
  exec result, min / max info, cloaking, application ids), the window list capability and
  the Windowing Alternate Secondary Drawing Orders (windows, icons and cached icons,
  notification icons, desktop state); RDPGFX MapSurfaceToWindow / MapSurfaceToScaledWindow.
  Qt: frameless local windows cut out of the session desktop (shape from the visibility
  rectangles, resize margins hidden), input mapped to the desktop, activation, minimize /
  restore / close through system commands, window and task bar icons, notification area icons (QSystemTrayIcon, clicks
  and balloons), the remote pointer; the exec error is shown and the
  session ends with the program. RdpViewerWidget `remoteApp*` properties, `remoteAppFailed`.
- USB redirection (MS-RDPEUSB): `--usb VVVV:PPPP | addr:BUS:ADDRESS | auto`, `--usb-list`;
  control and device channels, ADD_DEVICE description (hardware / compatibility ids,
  composite devices), every TS_URB function of FreeRDP (configuration and interface selection
  with pipe handles, control / vendor / class / descriptor / feature / status requests,
  Microsoft OS descriptors, bulk, interrupt and isochronous transfers, pipe abort / reset,
  frame numbers), IO controls, device text, cancellation and no-ack requests, on libusb (python-libusb1) with
  asynchronous transfers, kernel driver detach / re-attach and hotplug.
  RdpViewerWidget `usbDevices`; extra `rdpymanyqt[usb]`.

## Packaging:

- Wheels for CPython 3.11 - 3.15 (iOS / Android 3.13 - 3.15) and for 32-bit Windows; the
  Windows ARM64 wheels are now tested too.
- The Cython decoders use typed memoryviews instead of the NumPy C API: NumPy is no longer a
  build dependency, which fixes the iOS and Android builds (PyPI has no iOS / Android NumPy;
  Flet's index pypi.flet.dev has it for CPython 3.12 - 3.14, not 3.15, so the build does not
  depend on it). Decoded output is byte-identical. To install on iOS / Android:
  `pip install --extra-index-url https://pypi.flet.dev rdpymanyqt`.
- iOS / Android wheels are tested in the simulator / emulator (`python -m rdpy.selftest`, the
  wheel checks now in the package). `tools/cibw.py` asks pip what Flet's index has for each
  Python version: NumPy and PyAV (H.264) are installed where they exist (3.13, 3.14) and the
  other versions' tests are skipped (3.15, wheels still built), automatically following the
  index; a simulator / emulator failure rebuilds the wheels without tests with a warning
  (`RDPY_MOBILE_TESTS=auto|required|off`). The Android job enables KVM for the emulator.
- Intel macOS installs cryptography 48 (the last release with an Intel wheel) instead of
  compiling cryptography 49+ from source; wheel tests never compile cryptography.
- `project.license` is an SPDX expression (setuptools >= 77) instead of the deprecated table.
- Every push to main / master publishes the release v<version>, force-moving its tag and
  replacing its assets, even when a platform build fails.
- Builds survive download outages ("HTTP Error 504: Gateway Time-out" from GitHub release
  downloads): cibuildwheel's downloads are cached between runs, retried for 15 minutes with
  mirrors (`tools/cibw.py`), a run that fails with a network error is restarted, and the
  release job retries its GitHub calls.
