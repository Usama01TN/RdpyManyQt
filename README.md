# RdpyManyQt

![RdpyManyQt](branding/banner.png)

## Project description:

RdpyManyQt is a Python-based remote desktop client that brings Microsoft Remote Desktop Protocol (RDP) functionality into a desktop application. Built with Twisted for networking and ManyQt for its graphical interface, it provides a straightforward way to connect to and interact with remote desktop machines.

[![screenshot](screenshot.png)](https://youtu.be/dQw4w9WgXcQ)

## Installation:

```sh
pip install rdpymanyqt --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0
```

To use the H.264 decoding feature, please install it as follows:

```sh
pip install "rdpymanyqt[h264]" --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0
```

Serial port, smart card and USB redirection need optional packages:

```sh
pip install "rdpymanyqt[serial]" --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0      # pyserial
pip install "rdpymanyqt[smartcard]" --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0   # pyscard (+ the PC/SC service: pcscd on Linux)
pip install "rdpymanyqt[usb]" --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0         # python-libusb1 (+ libusb: bundled on Windows, the libusb-1.0
                                      # package on Linux, brew install libusb on macOS)
```

On iOS and Android, PyPI has no wheels of NumPy, PyAV or cryptography: add Flet's package
index, which has them (and PyAV for H.264) for CPython 3.12 - 3.14:

```sh
pip install --extra-index-url https://pypi.flet.dev "rdpymanyqt[h264]" --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0
```

(with Briefcase or another app packager, set `PIP_EXTRA_INDEX_URL=https://pypi.flet.dev`).
`python -m rdpy.selftest` checks an installation: compiled decoders, NumPy, PyAV when present
and the device redirection modules.

### Smooth video and sound:

Video decoding and audio playback need native code to run in real time:

* Install PyAV (`pip install "rdpymanyqt[h264]" --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0`); without it the server falls back to much
  slower codecs.
* Build the Cython decoders: run `pip install .` from the project folder (on Windows this
  needs the *Microsoft C++ Build Tools*). At start-up the client logs which decoders are
  compiled and warns about the pure Python ones.
* Sound plays through Qt Multimedia with any binding ManyQt supports (PyQt5, PyQt6,
  PySide2, PySide6). ManyQt prefers PyQt5 when several are installed; set `QT_API=pyqt6`
  to choose another one.

The graphics pipeline is decoded on a worker thread so the window, the network and the
audio stay responsive. Set `RDPY_GFX_THREAD=0` to decode on the network thread instead.

### Building and releasing (all platforms):

`.github/workflows/build-release.yml` builds RdpyManyQt with
[cibuildwheel](https://cibuildwheel.pypa.io) on GitHub Actions:

| Platform                      | Architectures                     | Python                                       |
|-------------------------------|-----------------------------------|----------------------------------------------|
| Windows                       | x86-64, x86 (32-bit), ARM64       | 3.11 - 3.15                                  |
| Linux (manylinux + musllinux) | x86-64, ARM64                     | 3.11 - 3.15                                  |
| macOS (11+)                   | Intel, Apple Silicon              | 3.11 - 3.15                                  |
| iOS                           | device, simulator (ARM64, x86-64) | versions with iOS support (3.13 - 3.15)      |
| Android                       | arm64-v8a, x86-64                 | versions with Android support (3.13 - 3.15)  |

plus a pure-Python wheel (`py3-none-any`, any platform) and the source archive. Every desktop
wheel is installed and checked (`tools/check_wheel.py`, i.e. `python -m rdpy.selftest`) before
it is kept, with PyAV installed next to it so that the H.264 decoder is tested too (PyAV has no
wheel for 32-bit Windows: that check runs without it). The decoders need Cython and a C compiler to build, not NumPy (NumPy is only a
runtime dependency).

iOS and Android wheels are tested too, in the iOS simulator and the Android emulator, with their
dependencies from [Flet's index](https://pypi.flet.dev). cibuildwheel can only run what the
machine can run, so each architecture that can be tested is built, and tested, by a job that can
run it (`.github/workflows/build-release.yml`):

| Mobile wheel          | Tested by                                       | How                                   |
|-----------------------|-------------------------------------------------|---------------------------------------|
| iOS arm64 simulator   | the Apple Silicon Mac job (`macos-latest`)      | simulator                             |
| iOS x86-64 simulator  | the Intel Mac job (`macos-15-intel`)            | simulator, natively                   |
| iOS arm64 device      | nothing: no device in CI                        | static check                          |
| Android x86-64        | the x86-64 Linux job                            | emulator (KVM)                        |
| Android arm64-v8a     | nothing: no KVM on GitHub's arm64 Linux runners, no nested virtualization on its arm64 Macs | static check |

The static check (`tools/check_mobile_wheels.py`, standard library only) runs on every mobile
wheel, tested or not. It reads the headers of the compiled modules and reports as errors a
CPU that is not the one of the wheel tag, an iOS platform that is not the tag's (device or
simulator), an iOS minimum newer than the tag's, and a platform wheel without any compiled
module; as warnings, libraries that the app must provide and Android modules that are not aligned
to 16 KB (needed on devices with 16 KB pages; CPython's Android build environment links that way).
Like a failed simulator test, it shows annotations but never blocks the release. The log of
`tools/cibw.py` says, for each wheel it does not test, why.

What can be tested depends on the Python version and the architecture, because the index has
other versions of the dependencies for each. Nothing is hard-coded: before building,
`tools/cibw.py` asks pip what the index has for each Python version and architecture (NumPy
required, PyAV optional for H.264), prints what pip chose (`resolved: numpy ..., cryptography
...`), and skips the tests of a Python version that lacks a dependency (the run names it; the
wheel is still built). They start automatically once the index publishes it. For the two
packages that behave differently, as of December 2026 (iOS device and both simulators, Android
arm64-v8a and x86-64; the index also has armeabi-v7a builds, and x86 ones for older Pythons, which are not built here):

| Python | cryptography                  | pycryptodome                         |
|--------|-------------------------------|--------------------------------------|
| 3.13   | 43.0.1 (fatal without OpenSSL's legacy provider) | 4.4.0 (3.23.0 older builds) |
| 3.14   | 48.0.0 (only warns)           | 4.4.0 (3.23.0 older builds)          |
| 3.15   | 43.0.1, `abi3` wheels         | 3.23.0, `abi3` wheels                |

A simulator or emulator that fails does not lose the wheels: they are built again without tests
and the run shows a warning.

Things that an app packager normally provides are supplied to those tests. On Android, the
wheels of Flet's index need shared libraries that other wheels ship in `site-packages/opt/lib`
(`libc++_shared.so` for NumPy, `libavformat.so`... for PyAV): the emulator test app has no
packager to copy them into the APK, so `rdpy.selftest` loads them first (and the NDK's
`libc++_shared.so`, put next to the test files by `tools/android_libcxx.py`, when no wheel has
one). On iOS, the cryptography wheels cannot load OpenSSL 3's legacy provider and the native
modules of PyCryptodome cannot be loaded. The client does not depend on any of that: RC4, MD4 and
DES (RDP standard security, licensing, NTLM) come from `rdpy.core.rc4`, `rdpy.core.md4` and
`rdpy.core.des`, which use cryptography, PyCryptodome or hashlib when they work and a pure Python
implementation otherwise (the self test checks all of them against the RFC vectors), and on iOS
and Android `import rdpy` sets `CRYPTOGRAPHY_OPENSSL_NO_LEGACY=1` (unless the application set it)
before cryptography is imported, because cryptography up to 44 refuses to be imported without
that provider.
`RDPY_MOBILE_TESTS=required` makes a failed mobile test fail the build, `off` skips them.

Every push to `main` / `master` (and every tag `v*`, or a manual run of the workflow)
publishes the GitHub release **v&lt;version&gt;** (`version` in `pyproject.toml`) with every
wheel and a `SHA256SUMS.txt`: the tag is force-moved to the built commit and the release
assets are replaced. Bump the version to start a new release instead of updating the current
one. The release is published even if a platform fails (the run is still marked failed and
the release notes say wheels are missing). Pull requests only build. To (re)tag by hand:

```sh
python tools/build.py release      # force-tags v<version> on HEAD and force-pushes the tag
```

Network outages do not fail the build: the workflow keeps cibuildwheel's downloads (Python
installers, virtualenv, iOS / Android Pythons) in the GitHub Actions cache, and runs
cibuildwheel through `tools/cibw.py`, which retries each download for 15 minutes (falling back
to mirrors of GitHub release files, checksums verified) and restarts a run that failed with a
network error. The release job retries its GitHub calls the same way.

The mobile wheels are libraries for app packagers (Briefcase, pyside6-android-deploy);
running the client on a phone also needs a Qt binding built for it (the other dependencies
come from PyPI and Flet's index).

32-bit Windows and Windows ARM64: recent cryptography releases (needed by pyOpenSSL) publish
no wheels there, so install with `pip install --only-binary cryptography rdpymanyqt` to get
the last release that has one instead of compiling it (Intel Macs get it automatically).

Local builds: `python tools/build.py wheel | pure | sdist | cibw [android|ios] | check`.

## Usage:

```sh
rdpyqt [options] ip[:port]
```

### Options:

| Option                | Description                                                           | Default            |
|-----------------------|-----------------------------------------------------------------------|--------------------|
| `-u`                  | Username                                                              | (empty)            |
| `-p`                  | Password                                                              | (empty)            |
| `-d`                  | Domain                                                                | (empty)            |
| `-w`                  | Width of screen                                                       | `1280`             |
| `-h`                  | Height of screen                                                      | `1024`             |
| `-kt`                 | Keyboard type (see values below)                                      | `IBM_101_102_KEYS` |
| `-kl`                 | Keyboard layout (see values below)                                    | `US`               |
| `--swap-alt-meta`     | Swap Alt and Meta (Windows/Super/Command) keys                        | (disabled)         |
| `--disable-avc444`    | Disable AVC444/AVC444v2 and use AVC420 only                           | (disabled)         |
| `--drive [NAME=]PATH` | Redirect a local directory to the server as a drive (can be repeated) | (none)             |
| `--printer SPEC`      | Redirect a printer (can be repeated, see *Device redirection*)        | (none)             |
| `--serial NAME=PATH`  | Redirect a serial port (can be repeated)                              | (none)             |
| `--parallel NAME=PATH`| Redirect a parallel port (can be repeated)                            | (none)             |
| `--smartcard`         | Redirect the local smart card readers                                 | (disabled)         |
| `--usb SPEC`          | Redirect a USB device (can be repeated, see *USB redirection*)        | (none)             |
| `--app PROGRAM`       | RemoteApp: run one program, its windows as local windows              | (desktop)          |

#### `-kt` Keyboard Type values:

| Value              | Description                            |
|--------------------|----------------------------------------|
| `IBM_PC_XT_83_KEY` | IBM PC/XT 83-key keyboard              |
| `OLIVETTI`         | Olivetti keyboard                      |
| `IBM_PC_AT_84_KEY` | IBM PC/AT 84-key keyboard              |
| `IBM_101_102_KEYS` | IBM 101/102-key keyboard (most common) |
| `NOKIA_1050`       | Nokia 1050 keyboard                    |
| `NOKIA_9140`       | Nokia 9140 keyboard                    |
| `JAPANESE`         | Japanese keyboard                      |

#### `-kl` Keyboard Layout values:

| Value                 | Language / Region       |
|-----------------------|-------------------------|
| `ARABIC`              | Arabic                  |
| `BULGARIAN`           | Bulgarian               |
| `CHINESE_US_KEYBOARD` | Chinese (US keyboard)   |
| `CZECH`               | Czech                   |
| `DANISH`              | Danish                  |
| `GERMAN`              | German                  |
| `GREEK`               | Greek                   |
| `US`                  | English (United States) |
| `SPANISH`             | Spanish                 |
| `FINNISH`             | Finnish                 |
| `FRENCH`              | French                  |
| `HEBREW`              | Hebrew                  |
| `HUNGARIAN`           | Hungarian               |
| `ICELANDIC`           | Icelandic               |
| `ITALIAN`             | Italian                 |
| `JAPANESE`            | Japanese                |
| `KOREAN`              | Korean                  |
| `DUTCH`               | Dutch                   |
| `NORWEGIAN`           | Norwegian               |

Example:

```sh
rdpyqt -u user -p password -w 1920 -h 1080 rdp_server:3389
```

### Options:

| Option                             | Description                                                                                                                                    | Default  |
|------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------|----------|
| `--bpp 15\|16\|24\|32`             | Colour depth. The graphics pipeline is 32-bit only, so a lower depth uses legacy bitmap updates                                                | `32`     |
| `--gfx on\|off`                    | Graphics pipeline (H.264, RemoteFX) or legacy bitmap updates                                                                                   | `on`     |
| `--clipboard off\|text\|files`     | Clipboard sharing; `off` does not open the clipboard channel. `--no-clipboard` = `off`                                                         | `files`  |
| `--microphone`                     | Redirect the local microphone to the server (MS-RDPEAI, PCM)                                                                                   | off      |
| `--no-sound`                       | Do not play the remote sound                                                                                                                   | sound on |
| `--audio-latency MS`               | Smallest audio buffer                                                                                                                          | `60`     |
| `--share DIR[=NAME]`               | Same as `--drive NAME=DIR`                                                                                                                     |          |
| `--size WIDTHxHEIGHT`              | Same as `-w` / `-h`                                                                                                                            |          |
| `--proxy URL`                      | SOCKS5 or HTTP CONNECT proxy for the RDP connection (see *Connecting through a proxy*) | direct   |
| `--connect-timeout MS`             | Timeout for opening TCP (including a proxy handshake) and then for the RDP connection sequence                                                 | `15000`  |
| `--timeout MS`                     | Drop a connection whose data is not acknowledged in time; TCP keep-alive (5 s, every 2 s, 3 probes) detects a dead server | `9000`   |
| `--shell COMMAND`, `--workdir DIR` | Start a program instead of the desktop (the server policy must allow it)                                                                       |          |
| `--no-dynamic-resolution`          | Resizing the window reconnects with the new size instead of using the display control channel (`--dynamic-resolution` turns it back on)        | dynamic  |
| `--scale-desktop PERCENT`          | Remote desktop scale factor, 100 - 500                                                                              | `100`    |
| `--scale-device 100\|140\|180`      | Remote device scale factor                                                                                           | `100`    |
| `--app-cmd ARGS`, `--app-workdir DIR`, `--app-hidef on\|off` | Command line, working folder and Enhanced RemoteApp of `--app` (see *RemoteApp*)                                    |          |
| `--usb-list`                       | List the local USB devices (bus, address, ids) and exit                                                                                        |          |

### Connecting through a proxy

Use `--proxy` before the RDP server name. The proxy must allow TCP connections to the
server's RDP port (3389 by default). Leave the option out for a direct connection.

```sh
rdpyqt --proxy socks5://proxy.example.com:1080 -u alice desktop.example.com
rdpyqt --proxy http://bob@proxy.example.com:8080 -u alice desktop.example.com:3390
```

The second command prompts for Bob's proxy password and Alice's RDP password separately.
Use `user@host` to keep the proxy password out of the command line. The full URL also
accepts `user:password@host`. Percent-encode special characters in either field, for example
`%40` for `@`. Enclose IPv6 addresses in brackets when specifying a port.

| Proxy URL | Default port | Optional authentication |
|-----------|--------------|-------------------------|
| `socks5://host` | 1080 | User name and password |
| `http://host` | 80 | HTTP CONNECT with Basic authentication |

Use a trusted connection to the proxy. Both methods send proxy credentials before RDP
starts, without encryption on that first hop. The proxy resolves the RDP server name.
Certificate checks still use the RDP server name and port. Reconnects use the same proxy,
and a failed proxy connection never falls back to a direct connection.

In the demo, enter the URL in **Proxy**. In an application, set the `proxy` property
before `connectToHost()`. Give the full URL for authenticated proxies since the widget
does not prompt. Supply passwords at runtime to keep them out of Qt Designer files.

```python
viewer.setProxy('socks5://proxy.example.com:1080')
viewer.connectToHost()
```

Call `viewer.setProxy('')` to connect directly next time. The separate `--rdp2tcp` option
forwards traffic through an established RDP session.

### Security:

The protocols the client offers are controlled by the security settings (`NlaSecurity`,
`TlsSecurity`, `RdpSecurity`, `IgnoreCertificate`). The strongest enabled protocol is tried
first; when the server refuses it the next enabled one is tried.

| Option                      | Related setting                | Effect                                                    |
|-----------------------------|--------------------------------|-----------------------------------------------------------|
| `--sec nla\|tls\|rdp`       | `/sec:`                        | Offer only this protocol                                  |
| `--sec-nla on\|off`         | `NlaSecurity`                  | Network Level Authentication (needs user + password)      |
| `--sec-tls on\|off`         | `TlsSecurity`                  | TLS transport security                                    |
| `--sec-rdp on\|off`         | `RdpSecurity`                  | Legacy RDP security layer (experimental)                  |
| `--cert ignore\|tofu\|deny` | `/cert:` / `IgnoreCertificate` | Server certificate check, default `tofu`                  |
| `--security max`            |                                | NLA + TLS only, no RDP security, strict certificate check |
| `--security compat`         |                                | Every protocol, self-signed certificates accepted         |

Certificate modes: `deny` accepts only a certificate chained to a trusted authority (the
system store, Windows included) and issued to the host name. `tofu` accepts those too;
otherwise it remembers the first certificate seen for `host:port` in
`~/.config/rdpymanyqt/known_hosts` (`%APPDATA%\rdpymanyqt\known_hosts` on Windows) and refuses a
different one later (possible man-in-the-middle). The check runs during the TLS handshake,
before any credential is sent. When a certificate is refused, the disconnect dialog shows its
fingerprint with a **Trust this certificate** button. `ignore` accepts anything.

### Embedding: RdpViewerWidget and Qt Designer:

`rdpy.ui.rdpviewer.RdpViewerWidget` is a self-contained widget for your own applications.
Every RdpyManyQt feature is a Qt property (editable in Designer), a constructor keyword and a
getter / slot setter:

| Group      | Properties                                                                                                                                                                  |
|------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Connection | `host`, `port`, `proxy`, `username`, `password`, `domain`, `clientName`, `desktopWidth`, `desktopHeight`, `connectTimeout`, `ackTimeout`, `autoConnect`, `shell`, `workingDirectory` |
| Display    | `colorDepth` (*ColorDepth*), `graphicsPipeline`, `avc444`                                                                                                                   |
| Devices    | `clipboardMode` (*ClipboardMode*), `soundEnabled`, `microphoneEnabled`, `audioLatency`, `drives` (`'NAME=PATH'` list; also `addDrive()`, `removeDrive()`, `clearDrives()`)  |
| Redirection| `printers` (`--printer` descriptions; `addPrinter()`, `clearPrinters()`), `serialPorts`, `parallelPorts` (`'NAME=PATH'`; `addSerialPort()`, `addParallelPort()`, `clearPorts()`), `smartcardEnabled`, `smartcardFilter`, `usbDevices` (`--usb` descriptions; `addUsbDevice()`) |
| Session    | `dynamicResolution` (the remote resolution follows the widget, off by default), `remoteApp`, `remoteAppArguments`, `remoteAppWorkingDirectory` (RemoteApp: the program's windows are shown as separate windows) |
| Keyboard   | `keyboardLayout` (*KeyboardLayout*), `keyboardType` (*KeyboardType*), `swapAltMeta`                                                                                         |
| Security   | `nlaSecurity`, `tlsSecurity`, `rdpSecurity`, `certificateMode` (*CertificateMode*), `securityPreset` (*SecurityPreset*)                                                     |

Enumerations are nested `IntEnum`s registered with Qt: `State`, `ColorDepth` (Bpp15...Bpp32),
`ClipboardMode` (Off, Text, Files), `CertificateMode` (Ignore, Tofu, Deny), `SecurityPreset`
(Custom, Default, Maximum, Compatible), `KeyboardLayout` (US, FRENCH, GERMAN... Windows layout
ids), `KeyboardType`, `TransferDirection` (Upload, Download), `TransferStatus` (Completed,
Partial, Cancelled). Setters also accept the int value or the name (`colorDepth=16`,
`clipboardMode='files'`).

Methods: `connectToHost()`, `disconnectFromHost()`, `getState()`, `isConnected()`,
`isLoggedOn()`, `getSessionReport()`, `getSessionInfo()`, `saveScreenshot(path)`,
`sendFiles(paths)`, `getCertificateRejection()`, `trustCertificate()`, `getLastError()`.

Signals: `connected`, `disconnected(reason)`, `connectionFailed(reason)`, `stateChanged(State)`,
`loginScreenReached`, `desktopReached`, `logonFailed(message)`, the file transfer signals
below, `printJob(printer, title, bytes, destination, error)` and `remoteAppFailed(reason)`.

```python
from rdpy.ui.rdpviewer import RdpViewerWidget, ensureQtReactor
ensureQtReactor()                    # before anything imports twisted.internet.reactor
viewer = RdpViewerWidget(host='server', username='user', password='secret',
                         certificateMode='tofu', connected=lambda: print('connected'))
viewer.connectToHost()
```

Demo: `python -m rdpy.ui.rdpviewer.main`. For **Qt Designer**, set `PYQTDESIGNERPATH` to the
installed `rdpy/ui/rdpviewer` folder (it contains `rdpviewerplugin.py`) and start Designer with
the Python plugin loader (pyqt5-tools / pyqt6-tools): the widget appears in the *RdpyManyQt*
group. Logo and banner are in `branding/` (SVG, PNG, ICO).

### Logon events:

The client tells apart the two stages of a connection, from what the server sends
(MS-RDPBCGR Save Session Info notification):

| Event        | When                                                                                      | rdpyqt option           | Qt signal (QRemoteDesktop / RdpViewerWidget) | Observer callback                   |
|--------------|-------------------------------------------------------------------------------------------|-------------------------|----------------------------------------------|-------------------------------------|
| Login screen | the first picture is shown before the user is logged on (Windows logon or welcome screen) | `--on-login-screen CMD` | `loginScreenReached`                         | `onLoginScreen()`                   |
| Desktop      | the server notifies that the user is logged on and the desktop starts                     | `--on-desktop CMD`      | `desktopReached`                             | `onDesktopReady()`                  |
| Logon error  | the server reports a logon error or warning (bad password, password must change...)       | `--on-logon-error CMD`  | `logonError(str)` / `logonFailed(str)`       | `onLogonError(type, data, message)` |

Commands run without blocking the client, with `RDP_EVENT`, `RDP_HOST`, `RDP_PORT`, `RDP_USER`
and `RDP_LOGON_MESSAGE` in their environment. `RdpViewerWidget.getState()` also reports
`loginScreen` and `desktop`. With autologon the desktop event may come without a login screen
event; servers that never send logon notifications (xrdp) only produce the login screen event.

```sh
rdpyqt -u user -p password --on-desktop "notify-send 'RDP desktop ready'" server
```

### File transfer events:

Copies through the clipboard and files the server reads or writes on a shared drive are
reported (direction *upload* = local files going to the server, *download* = files received):

| Event                            | Observer callback                                          | Qt signal (QRemoteDesktop / RdpViewerWidget) | rdpyqt hook               |
|----------------------------------|------------------------------------------------------------|----------------------------------------------|---------------------------|
| Clipboard transfer started       | `onFileTransferStarted(direction, items, totalBytes)`      | `fileTransferStarted`                        | `--on-transfer-start CMD` |
| Clipboard transfer progress      | `onFileTransferProgress(direction, doneBytes, totalBytes)` | `fileTransferProgress`                       |                           |
| Clipboard transfer finished      | `onFileTransferFinished(direction, paths, bytes, status)`  | `fileTransferFinished`                       | `--on-transfer-done CMD`  |
| Shared-drive file read / written | `onDriveFileTransferred(direction, path, bytes)`           | `driveFileTransferred`                       | `--on-transfer-done CMD`  |
| Document printed (or failed)     | `onPrintJob(printer, title, bytes, destination, error)`    | `printJob`                                   | `--on-print CMD`          |

`status` is *completed*, *partial* (the paste stopped before the end) or *cancelled*. Uploads
finish when the server has read every byte of the pasted files; downloads when every file is
saved locally (the paths of the local copies are given). Hooks receive `RDP_TRANSFER_KIND`
(clipboard / drive), `RDP_TRANSFER_DIRECTION`, `RDP_TRANSFER_ITEMS`, `RDP_TRANSFER_BYTES`,
`RDP_TRANSFER_PATHS` (separated by the system path separator) and `RDP_TRANSFER_STATUS`. In
RdpViewerWidget, direction and status are `TransferDirection` / `TransferStatus` values.
`--on-print` hooks receive `RDP_PRINT_PRINTER`, `RDP_PRINT_TITLE`, `RDP_PRINT_BYTES`,
`RDP_PRINT_DESTINATION` (CUPS job, file...), `RDP_PRINT_STATUS` (*printed* / *failed*) and
`RDP_PRINT_ERROR`.

### Smart sizing:

The remote desktop is always centred in the widget. Without smart sizing it is shown 1:1 (black
margins when the widget is larger than the remote resolution; in `rdpyqt` resizing the window
reconnects with the new size, which then fills it).

By default the remote resolution follows the window: when the server offers the display
control channel it changes without reconnecting (see *Dynamic resolution*), otherwise resizing
the window reconnects with the new size. With **smart sizing** (as mstsc's *Smart sizing* and the `/smart-sizing` option)
the remote desktop keeps its resolution and is scaled to cover the whole window instead (no
black bars, as common remote desktop clients), with no reconnection; the mouse is mapped back to remote
coordinates. `--keep-aspect` / *Keep aspect ratio* letterboxes with black bars instead.

- `rdpyqt --smart-sizing ...` (`--keep-aspect` for black bars); switch it at any time with
  Shift + right-click > *Smart sizing* / *Keep aspect ratio (black bars)*.
- RdpViewerWidget: `smartSizing` and `keepAspectRatio` properties (the remote resolution is
  `desktopWidth` x `desktopHeight`, or the widget size when connecting).
- QRemoteDesktop: `setSmartSizing(enabled, keepAspectRatio)`, `toRemote(x, y)`.

What smart sizing covers: scaled painting with smooth filtering (partial repaints identical to a
full repaint, no seams), black letterbox bars, mouse moves / clicks / wheel mapped to remote
coordinates (clamped at the edges), the remote pointer scaled with its hot spot consistently,
resolution changes decided by the server (Demand Active, RDPGFX ResetGraphics) followed
without reconnecting, window resize / maximize / full screen without reconnecting, HiDPI
displays, switching on and off at any time (a window goes back to 1:1; an embedded widget
adopts its layout size and the session follows), and screenshots at the full remote resolution.

### Logging:

The library logs warnings and errors only, so applications embedding RdpViewerWidget keep a
quiet terminal; `rdpyqt` shows INFO messages. Set `RDPY_LOG_LEVEL=DEBUG` (or `INFO`, `ERROR`,
`NONE`) in the environment, or call `rdpy.core.log.set_level()`, to change it.

### Disconnecting:

Closing the window performs an orderly protocol disconnect: input stops, the local audio
devices, decoder and drive threads are released, the Disconnect Provider Ultimatum (reason
*user requested*) is sent and the client waits for the server to close its side (forcing the
socket closed after 2 s at most), then exits. A protocol error ends the session at once with the
cause in the disconnect dialog; an error inside a virtual channel (clipboard, sound, drives...)
only drops that message.

Every way of ending the client disconnects the same clean way (tested against the protocol implementation's
server, which then logs *ERRINFO_LOGOFF_BY_USER*, as for its own client):

| How it ends                                          | What happens                                                                       |
|------------------------------------------------------|------------------------------------------------------------------------------------|
| Window closed                                        | disconnect, then exit (no "session ended" dialog)                                  |
| Ctrl+C, SIGTERM, SIGHUP, Ctrl+Break                  | the same, exit code 128 + signal                                                   |
| `QApplication.quit()` / computer logout or shutdown  | `aboutToQuit` disconnects every open session (2.5 s max) before exit               |
| Window holding an `RdpViewerWidget` closed           | the close waits for the disconnect (3 s max), then completes                       |
| `RdpViewerWidget` deleted, or `disconnectFromHost()` | the session is closed; `disconnected('closed by the user')`, never an error signal |

Applications embedding the client call `rdpy.ui.qt.installCleanExit(app)` after starting the
reactor to get the same behaviour (RdpViewerWidget installs the `aboutToQuit` part itself).
As with standard remote desktop clients, disconnecting leaves the Windows session *disconnected* (the user
stays signed in, ready to reconnect); sign out from the Start menu, or set the server's time
limit for disconnected sessions, to end it.

### Session report, screenshot:

`--info` and `--screenshot FILE` run in the console only (no window): the client connects,
waits for the first picture plus `--wait SECONDS` (default 3), then prints the report and/or
saves the screen, and exits. `--json` prints the report as JSON. Exit codes: 0 ok,
1 bad arguments, 2 connection failed, 3 screenshot failed.

```sh
rdpyqt -u user -p password --info rdp_server
rdpyqt -u user -p password --screenshot desk.png --info --json rdp_server
```

The report shows what the client received while connecting, without any extra connection:
the remote computer (Windows version and build, NetBIOS/DNS names, server clock - from the
NTLM challenge when the server uses NLA), the logged-on user and session id, the security
protocol and RDP version, the features in use and the server certificate (subject, issuer,
validity, SHA-256/SHA-1 fingerprints, key, alternative names).

In the window, **Shift + right-click** opens the client menu (a plain right-click goes to the
remote machine): *Session info...*, *Screenshot...* and *Send files to the remote clipboard...*.
Files dropped on the window also go on the remote clipboard (paste with Ctrl+V). When the
session ends without being closed from the window, a dialog shows the server's reason with
**Reconnect** and **Close**.

### Clipboard:

Text and files are shared in both directions through the clipboard ([MS-RDPECLIP]):

* Copy files or folders in your local file manager and paste them in the remote session
  (Explorer shows its usual progress dialog).
* Copy files or folders in the remote session and press Ctrl+V locally once the console
  shows `clipboard: ... received`. They are downloaded into a temporary folder that is
  removed when the client exits, so paste them where you want to keep them. Downloads
  larger than 4096 MB are refused; set `RDPY_CLIPBOARD_MAX_MB` to change the limit.

### Drive redirection:

The `rdpdr` device redirection channel ([MS-RDPEFS]) shares drives, printers, serial and
parallel ports and smart cards.
Each `--drive` option shares a local directory with the remote session, where it
appears in Explorer as *NAME on HOSTNAME* (`\\tsclient\NAME`).
When `NAME` is omitted the directory name is used.

```sh
rdpyqt -u user -p password --drive docs=~/Documents --drive /mnt/usb rdp_server
```

The server cannot reach anything outside the shared directories: `..` components are
rejected, symbolic links and junctions that lead outside of a share are hidden and
denied, and the share root itself cannot be deleted or renamed. Byte-range locks are
enforced between the handles of the session; a conflicting lock request fails at once
instead of waiting. A drive whose directory is no longer available when reconnecting
is skipped with a warning.

### Device redirection: printers, serial / parallel ports, smart cards:

The other `rdpdr` devices use the standard device channels (`printer`, `serial`, `parallel`,
`smartcard`) and their `/printer`, `/serial`, `/parallel` and `/smartcard` options:

| Option                                       | Effect                                                                                                                                  |
|----------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| `--printer NAME[,DRIVER][,default]`          | Redirect the local printer `NAME` (CUPS queue on Linux / macOS / BSD, printer of the Windows spooler); `default` makes it the session's default printer |
| `--printer '*'`, `--printers`                | Redirect every local printer (the local default stays the default)                                                                      |
| `--printer file:FOLDER[,DRIVER]`             | A printer that saves each document in `FOLDER` (a PDF file with the default driver)                                                    |
| `--serial NAME=PATH[,DRIVER][,permissive]`   | Redirect a serial port: `COM1=/dev/ttyUSB0`, `COM2=COM5`, or a pyserial URL (`COM3=socket://host:7000`, `rfc2217://...`)               |
| `--parallel NAME=PATH`                       | Redirect a parallel port: `LPT1=/dev/usb/lp0` (a file or FIFO also works)                                                              |
| `--smartcard`, `--smartcard-filter TEXT`     | Redirect the local smart card readers (only those whose name contains `TEXT`)                                                          |

```sh
rdpyqt -u user -p password --printers --printer file:~/RDP-prints \
       --serial COM1=/dev/ttyUSB0 --smartcard rdp_server
```

**Printers** ([MS-RDPEPC]): the server installs each printer with the Windows driver named
by `DRIVER` and renders the documents with it; the client receives the result and gives it to
the local printing system. The default driver, *MS Publisher Imagesetter*, produces PostScript,
which CUPS converts for any printer (on macOS 14 and later, whose CUPS no longer converts
PostScript, and for `file:` printers the default is *Microsoft Print to PDF*). On Windows the
local printer's own driver is announced and the data is sent raw to the spooler. The printer
configuration the server stores (paper, trays...) is kept in `~/.config/rdpymanyqt/printers`
(`%APPDATA%\rdpymanyqt\printers`) and sent back at the next connection. Documents are
spooled to a temporary file (at most 2 GB) and printed when the server closes them; a
document the server abandons is discarded. Observers get `onPrintJob()` for each document.

**Serial ports** ([MS-RDPESP]): Windows applications see a COM port driven by `Serial.sys`;
its requests are emulated on top of pyserial: baud rate, line control, flow control
(RTS/CTS, DTR/DSR, XON/XOFF), modem lines, break, the Windows read / write timeouts
(`COMMTIMEOUTS`, including the interval and "return immediately" modes), `WaitCommEvent`
masks, purge, status and statistics. Reads, writes and waits run on their own threads, so a
pending read never blocks the other requests, and they are cancelled when the port is closed
or purged. `DRIVER` (`Serial`, `SerCx`, `SerCx2`) is accepted for compatibility;
`permissive` reports unsupported requests as successful.

**Parallel ports** ([MS-RDPESP]): what applications write to `LPTn` goes to the local device.

**Smart cards** ([MS-RDPESC]): the WinSCard calls of the session (smart card logon,
certificates, PIV / PKCS#11 middleware) run on the local readers through PC/SC: pcsc-lite on
Linux and BSD, the PCSC framework on macOS, WinSCard on Windows. The
pcsc-lite differences are converted (protocols, card states, error and control codes), and
the calls PC/SC lacks are emulated (card cache, transmit count, reader names as attributes,
device type). Each context has its own threads, `SCardGetStatusChange` waits on its own PC/SC
context so it never delays the other calls, and like Windows a transaction left idle for
5 seconds is ended with a card reset (`RDPY_SCARD_TRANSACTION_TIMEOUT_MS`, 0 to disable).

The session report (`--info`, `getSessionInfo()`) lists the redirected printers, ports and
smart cards.

### Dynamic resolution:

With the display control channel ([MS-RDPEDISP]), resizing the
`rdpyqt` window changes the resolution of the session without reconnecting: the client sends
the new monitor layout (even width, 200 - 8192 pixels, within the server's largest area, at most
one every 500 ms, the last size wins) and the server switches with an RDPGFX ResetGraphics or,
without the graphics pipeline, a deactivation-reactivation sequence. Servers that do not open
the channel (Windows 7 and older, xrdp...) keep the reconnection. When the channel opens and the
window changed size while connecting, the session takes the window size at once.

- `rdpyqt`: on by default, `--no-dynamic-resolution` to reconnect instead; `--scale-desktop` /
  `--scale-device` set the scale factors sent with the layouts (and at connection time).
- RdpViewerWidget: `dynamicResolution` property (off by default: the remote resolution stays
  `desktopWidth` x `desktopHeight`).
- Controller: `setDynamicResolution()`, `isDynamicResolutionActive()`,
  `requestDesktopSize(width, height)`, `setScaleFactors()`; observers get
  `onDynamicResolutionReady()` and `onDesktopResize(width, height)`.

### RemoteApp:

With `--app` ([MS-RDPERP]) the server runs one program instead of the desktop
and each of its windows becomes a local window: menus, dialogs, tool windows and notification
area icons included, with their titles and icons, in the task bar.

```sh
rdpyqt -u user -p password --app '||notepad' server                     # published RemoteApp alias
rdpyqt -u user -p password --app 'C:\Windows\System32\notepad.exe' --app-cmd 'C:\notes.txt' server
rdpyqt -u user -p password --app 'program:||calc,workdir:C:\temp' server  # alternate application syntax
```

The program must be published as a RemoteApp on the server (`||alias`), or the server must
allow unlisted programs; otherwise the server refuses it and the reason is shown. The session
desktop covers the local screens; the windows are cut out of it at their place, their title bar
and borders are drawn by the server, so moving, resizing, maximizing and closing them work with
the mouse as on Windows (the server drags the windows with their content). Closing or
minimizing a window from the task bar asks the program; the session ends when the program
exits. `--app-hidef on` asks for Enhanced RemoteApp, where windows may get their own graphics
pipeline surfaces. On Wayland, where applications can not place their windows, the windows are
shown where the compositor puts them.

RdpViewerWidget: `remoteApp`, `remoteAppArguments`, `remoteAppWorkingDirectory` properties
(the widget shows a placeholder, the program's windows are separate windows) and the
`remoteAppFailed(reason)` signal. Controller: `setRemoteApp(app)` (`rail.RemoteApp` or a
the protocol implementation `/app` description), `getRailLayer()` for window commands, observers get
`onRailEvent(kind, ...)`; `rdpy.ui.rail_qt.RailManager` draws the windows.

### Visual effects (connection type):

What the server draws for the session: the desktop wallpaper, ClearType font smoothing, desktop composition (Aero), window
contents while dragging, menu animations and themes. The "Experience" tab of mstsc and FreeRDP's `/network`, `+wallpaper`,
`+fonts`, `+aero`, `+window-drag`, `+menu-anims` and `+themes` do the same; the tables are FreeRDP's, so the same
options give the same session. Leaving effects out saves bandwidth on slow links.

```sh
rdpyqt -u USER -p PASS --network modem server            # every effect off
rdpyqt -u USER -p PASS --network broadband-low --themes server   # ... and one back on
rdpyqt -u USER -p PASS --network lan --no-wallpaper --no-menu-anims server
```

`--network` is applied first (FreeRDP does the same), then the single switches; a later switch wins.

| `--network` (FreeRDP `FreeRDP_ConnectionType`) | Wallpaper | Font smoothing | Desktop composition | Window drag | Menu animations | Themes |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| `modem` (1) | off | off | off | off | off | off |
| `broadband-low` (2) | off | off | off | off | off | on |
| `satellite` (3) | off | off | on | off | off | on |
| `broadband`, `broadband-high` (4) | off | off | on | off | off | on |
| `wan` (5), `lan` (6), `autodetect` / `auto` (7) | on | on | on | on | on | on |

Without any option nothing is chosen: no connection type is sent and the effects are the ones RdpyManyQt always used
(no wallpaper, window drag, menu animations or cursor shadow; font smoothing, desktop composition and themes on).

| Switch (and its `--no-` form) | FreeRDP setting | RdpViewerWidget | Controller |
|---|---|---|---|
| `--wallpaper` | `FreeRDP_DisableWallpaper` | `wallpaper` | `setWallpaper()` |
| `--fonts` | `FreeRDP_AllowFontSmoothing` | `fontSmoothing` | `setFontSmoothing()` |
| `--aero` | `FreeRDP_AllowDesktopComposition` (also the Desktop Composition capability) | `desktopComposition` | `setDesktopComposition()` |
| `--window-drag` | `FreeRDP_DisableFullWindowDrag` | `fullWindowDrag` | `setFullWindowDrag()` |
| `--menu-anims` | `FreeRDP_DisableMenuAnims` | `menuAnimations` | `setMenuAnimations()` |
| `--themes` | `FreeRDP_DisableThemes` | `themes` | `setThemes()` |
| `--cursor-shadow` | `PERF_DISABLE_CURSOR_SHADOW` | `cursorShadow` | `setCursorShadow()` |
| `--cursor-blinking` | `PERF_DISABLE_CURSORSETTINGS` | `cursorBlinking` | `setCursorBlinking()` |

In `RdpViewerWidget`, `connectionType` (`ConnectionType.Modem`, `BroadbandLow`, `Satellite`, `BroadbandHigh`, `Wan`,
`Lan`, `AutoDetect`, or `Default` = none) sets the six effects of FreeRDP's table, and the properties above change one
each (set `connectionType` first). `getVisualEffects()` returns what the next session will use. They are sent while the
session is established: a change applies to the next connection. In a RemoteApp session the wallpaper stays off and
window contents are shown while dragging, unless you set those two yourself.

```python
viewer = RdpViewerWidget(host="server", connectionType="modem", themes=True)
controller.setConnectionType("broadband-low")  # RDPClientController, before connecting
controller.setVisualEffect("fonts", True)      # FreeRDP switch names work too
print(controller.getPerformanceFlags())        # what the Client Info packet carries
```

`rdpyqt --info` lists the effects in the session report. The module `rdpy.protocol.rdp.visualeffects` has the tables and
`VisualEffects.flags()` / `fromFlags()` (FreeRDP's `freerdp_performance_flags_make` / `_split`).

### USB redirection:

`--usb` ([MS-RDPEUSB]) hands local USB devices to the server, where their
Windows drivers run: control, bulk, interrupt and isochronous transfers, configuration and
interface selection, Microsoft OS descriptors, stall recovery, cancellation. While redirected
the device is taken from the local drivers; it is given back when the session ends, when the
server lets it go, and when it is unplugged.

| `--usb` value                       | Devices                                                                    |
|-------------------------------------|----------------------------------------------------------------------------|
| `VVVV:PPPP`, `id:VVVV:PPPP[#...]`   | by vendor and product id (hexadecimal, as `lsusb` prints them)            |
| `addr:BUS:ADDRESS[#...]`            | by bus and device number (decimal as `lsusb` prints them, hex accepted)   |
| `auto`                              | the devices plugged in while connected (hubs excepted)                    |

```sh
pip install "rdpymanyqt[usb]" --find-links https://github.com/Usama01TN/RdpyManyQt/releases/expanded_assets/v3.9.0     # python-libusb1
rdpyqt --usb-list
rdpyqt -u user -p password --usb 0781:5567 --usb addr:1:7 server
```

Access rights: on Linux the user needs write access to the device (a udev rule such as
`SUBSYSTEM=="usb", ATTR{idVendor}=="0781", MODE="0660", GROUP="plugdev"`, or root); on Windows
the device needs the WinUSB driver (Zadig); on macOS some classes stay with the system (mass
storage, keyboards and mice). RdpViewerWidget: `usbDevices` property; controller:
`addUsbDevice(spec)` (or a `urbdrc.UsbDeviceBackend`); the session report lists the devices.

### Project lineage and credits:

**RdpyManyQt** by [UsamaTN](https://github.com/Usama01TN) is a fork of
[rdpyqt](https://github.com/nakagami/rdpyqt) by [Hajime Nakagami](https://github.com/nakagami), itself based on
[rdpy](https://github.com/citronneur/rdpy) by [Sylvain Peyrefitte](https://github.com/citronneur), licensed
[GPL-3.0-or-later](LICENSE).
It is not an official rdpyqt release. See [CHANGELOG.md](CHANGELOG.md) for the changes and [NOTICE](NOTICE) for credits
(including the protocol behavior it implements).

### Additional protocol channels:

All the virtual channels are in `rdpy/protocol/rdp/channels/` (one module per channel, like
the protocol implementation's `channels/` folder); import them as `rdpy.protocol.rdp.channels.<name>`. The names
used before 3.7.0 (`rdpy.protocol.rdp.<name>`) still import the same modules.

Available client-side protocol channels:

| Channel | Option | RdpViewerWidget | What it does |
|---|---|---|---|
| `ainput` (Advanced Input) | on by default, `--no-advanced-input` | `advancedInput` | Servers that support this channel open it: mouse and wheel events then use it (32-bit coordinates, relative moves, high resolution wheel) |
| `sshagent` (SSHAGENT) | `--ssh-agent` | `sshAgent` | Programs in the session use the local ssh-agent (SSH_AUTH_SOCK, or the Windows OpenSSH agent pipe: Python has no Unix sockets on Windows, so a Unix socket path there falls back to the OpenSSH agent service); keys never leave this computer |
| `rdpecam` (MS-RDPECAM) | `--camera`, `--camera-device NAME`, `--camera-test` | `cameraRedirection`, `cameraDevice` | The cameras of this computer appear in the session (Windows); H.264 with PyAV, MJPEG otherwise |
| `rdpei` (MS-RDPEI) | `--multitouch` | `multitouch` | Touch screens (up to 64 fingers) and pens (pressure, rotation, tilt, eraser) as real touch and pen input in Windows |
| `location` (MS-RDPEL) | `--location LAT,LON[,ALT]`, `--location auto` (Qt Positioning) | `location` | The session's location services get this position |
| `echo` (MS-RDPEECO) | `--echo` | `echoChannel` | Answers the server's round-trip measurements |
| `rdp2tcp` | `--rdp2tcp COMMAND` | `rdp2tcpCommand` | TCP forwarding through the RDP connection with the [rdp2tcp](https://github.com/V-E-O/rdp2tcp) tool (rdp2tcp.exe runs in the session) |
| `video` + `geometry` (MS-RDPEVOR, MS-RDPEGT) | `--video` (`--geometry` alone) | `videoRedirection` | Videos playing in the session come as H.264 and are drawn where they play, instead of being re-encoded as desktop updates |
| `encomsp` (MS-RDPEMSC) | `--encomsp` (on with `--assistance`), `--no-request-control` | `requestRemoteControl()` | Remote Assistance: requests the control of the novice's desktop; Shift + right-click > *Request control* / *View only* |
| `tsmf` (MS-RDPEV) | `--multimedia` | `multimediaRedirection` | Windows Media Player playback (WMV / VC-1, H.264, MPEG-2, WMA, MP3, AAC, AC-3) is sent compressed and decoded here (PyAV); the video is drawn where the player is, the audio plays on this computer's speakers |
| `rdpewa` (MS-RDPEWA) | `--webauthn` | `webAuthn` | passkey / security key sign-ins in the session (browsers, Windows Hello for Business) use the FIDO2 key plugged into this computer; its PIN is asked in a dialog. Needs `pip install fido2` (or `pip install .[webauthn]`); on Windows raw security key access needs administrator rights, on Linux access to the hidraw device |
| `remdesk` (Remote Assistance) | `--assistance FILE --assistance-password PASS` | `setRemoteAssistance(file, password)` | Connect as the expert of a Windows Remote Assistance invitation (.msrcincident); the address comes from the invitation |

Remote Assistance: `remdesk` authenticates the expert, `encomsp` requests the control.

### Support:

If RdpyManyQt is helpful and useful to you, a star on GitHub would mean a lot and helps others discover them. If you'd
like to support development further:

<p>
  <a href="https://ba9chich.com/fr/IninouUsama"><img src="https://img.shields.io/badge/ba9chich-Support%20me-E4002B?style=for-the-badge" alt="Support me on ba9chich"></a>
  <a href="https://ko-fi.com/usamatn"><img src="https://img.shields.io/badge/Ko--fi-Buy%20me%20a%20coffee-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Buy me a coffee on Ko-fi"></a>
</p>

- **Ba9chich (Leave a tip):** [ba9chich.com/fr/IninouUsama](https://ba9chich.com/fr/IninouUsama)
- **Ko-fi (Buy me a coffee for extra energy):** [ko-fi.com/usamatn](https://ko-fi.com/usamatn)

Thank you so much <3, have a nice day :)
