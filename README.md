# FreeDV GUI — Enhanced Client

This repository is a personal development fork of the [FreeDV GUI](https://github.com/freedv/freedv-gui) project, focused on modernizing the user interface and exploring additional capabilities for digital voice operation.

It tracks upstream FreeDV master, with source integrated through
`f97e5c23`, while retaining W2MWS enhancements and both RADE waveforms.

> **Important:** This is an independent fork and is not an official FreeDV release. For official FreeDV software, documentation, downloads, and support, visit [freedv.org](https://freedv.org/) and the [official FreeDV GUI repository](https://github.com/freedv/freedv-gui).

## Community & Support

Join the [FreeDV W2MWS Groups.io community](https://groups.io/g/FreeDV-W2MWS) for release announcements, testing feedback, questions, and discussion about this fork.

Download the latest builds from [GitHub Releases](https://github.com/msteele999/freedv-gui/releases).

View [release download statistics](RELEASE-STATISTICS.md).

## What's Different in This Fork?

The primary `w2mws` branch supports RADEV1 and RADEV2 in one W2MWS client, with
its modernized user interface, FreeDV Reporter and Callsign Watchlist. W2MWS.28
is in **unreleased preparation**, following published W2MWS.27; build, installer
and runtime validation remain release gates. The dedicated experimental release stream is retired for future
W2MWS releases. RADEV2 names a waveform, not a separate product identity.

## Discontinuation of Decoded Speech (Speech-to-Text)

**Decoded Speech transcription has been permanently discontinued.** Its processor and memory requirements, compatibility concerns with older processors, and limited community adoption led to this decision.

Historical, configuration-specific controlled Windows benchmarks demonstrated approximately **96% lower application CPU utilization during RADEV1 voice decoding** after removing the transcription engine. The previous implementation incurred significant processing overhead even when the Decoded Speech window was closed.

Users wishing to retain transcription may continue using **stable v3.0-dev-W2MWS.21** or **experimental v3.0-dev-W2MWS-radev2.11**. These legacy releases will remain available on GitHub, but transcription will no longer receive development, maintenance, or support.

Normal FreeDV digital voice decoding and native RADE text and callsign functionality are unaffected.

## Screenshots

### Independent Windows Workspace

![FreeDV Independent Windows workspace](docs/screenshots/independent-windows.png)

Independent Windows mode with the Control workspace and individual signal displays during live FreeDV operation.

<table>
<tr>
<td width="50%" valign="top">

<h3>Notebook Workspace</h3>

<img src="docs/screenshots/notebook-workspace.png" alt="FreeDV Notebook workspace" width="100%">

The traditional Notebook workspace remains available.

</td>
<td width="50%" valign="top">

<h3>FreeDV Reporter</h3>

<img src="docs/screenshots/freedv-reporter-dark.png" alt="FreeDV Reporter in Dark appearance" width="100%">

FreeDV Reporter shown in Dark appearance during live on-air activity.

</td>
</tr>
</table>

### Modernized User Interface

The interface has been updated while retaining the existing FreeDV operating workflow and capabilities.

Enhancements include:

- Modernized application layout and presentation
- Light, dark, and system appearance support
- Refined display settings
- More compact use of screen space
- Existing multi-pane/notebook workspace support retained
- Direct display controls retained and refined
- Improved clock/time display behavior
- Compatibility handling for multiple wxWidgets versions

The goal is to make FreeDV more comfortable to use on modern desktops without fundamentally changing how an experienced FreeDV operator uses the application.

The `wav` directory contains test files of modulated audio that you can use to test FreeDV (see the [USER_MANUAL](USER_MANUAL.md)).

## W2MWS .28 (Unreleased)

Target tag: `v3.0.1-W2MWS.28`. Application version: `3.0.1-W2MWS.28`.
Upstream master is integrated through `f97e5c2340f5d611c02c179487ec73ef27a4f8fb`.
This fork's production identity does not imply an official upstream 3.0.1 release.

- Analog/Digital switching compensates the 3 kHz offset in both directions using
  actual analog USB/LSB polarity, including forced digital LSB. Transition state
  preserves reversible switching across band-policy boundaries and is invalidated
  after manual QSY, controller replacement or failed CAT operations. Existing
  TX/Tune guards, followed-station anchors, frequency-only QSY and DIG-L fallback
  remain. This is not automatic migration of saved frequencies or a new frequency
  display convention.
- Reporter displays containing-mode metadata alongside the station's RADE waveform
  when supplied by the server. Carrier-only arrival, replacement and clearing are
  handled without changing the modem identity. Sorting and filtering use the
  displayed mode; Watchlist membership is retained when a filter hides a row.
- Linux AppImages choose compatible host GTK automatically, with bundled GTK as
  fallback. Set `FREEDV_APPIMAGE_GTK=bundled` to request the bundled stack explicitly.
  Both architectures require verification of automatic host selection, forced
  bundled selection and automatic fallback on a system without GTK.
- Integrate upstream audio-device handling corrections, including handling an
  absent default audio device. This does not establish USB endpoint recovery or
  resolution of reported hardware-specific audio failures.
- Update the pinned backend to `01468cc4dc58e8a07af1451ae51c0504f085f27b` while
  retaining the RADE pin, exact RADEV1 EOO patch and legacy callsign codec.
  Reporter test-server provenance now binds the upstream carrier-update correction.
- Use separate Native-validator-v6 and schema 6 provenance for .28. Retain the
  immutable .26/v4 and .27/v5 authorities and historical evidence.

RADEV1 remains the default; saved RADEV1/RADEV2 selections and independent Reporter
settings remain compatible. Both modes default to `qso.freedv.org`. The waveforms
are not interoperable over the air. V1 retains eight-character end-of-over callsigns;
V2 retains official text processing and compound callsigns up to 32 characters.
Product, installation and configuration identities, themes, HiDPI, workspaces,
Watchlist, recording, playback, voice keyer and existing CAT/TX safeguards remain.
Decoded Speech transcription remains permanently discontinued.

These are source changes, not completed .28 runtime or CI qualification. No new
performance gain, hardware fix or platform compatibility result is claimed.

## W2MWS.27 — FreeDV 3.0.0 (Historical release notes)

Target tag: `v3.0.0-W2MWS.27`; application version: `3.0.0-W2MWS.27`.
This preparation does not assert a published release or completed validation.

The production version drops the development suffix while retaining the
**FreeDV W2MWS** product, installation and configuration identities. W2MWS
remains an independent fork, not an official FreeDV distribution. Backend and
RADE 2.0.0 supply the shared voice pipelines and official RADEV2 text processing;
a separately namespaced legacy codec preserves RADEV1 end-of-over callsigns.
Legacy on-air compatibility is a design requirement; validation of this new
dependency combination remains required before release.

Settings **Test PTT** can reuse the active radio controller while receiving,
avoiding a second connection to an already owned port. Save changed PTT settings
before testing; testing is unavailable during transmission. Settings pages scroll
on smaller displays, and Reporter highlight updates avoid unnecessary complete
column refits. These changes do not establish a fix for any outstanding
hardware-specific shutdown, USB audio or display-label report.

The unified client supports both RADEV1 and RADEV2. Fresh configurations and missing or invalid mode settings default to RADEV1; valid saved selections are preserved. Select the mode while the modem is stopped; the selection persists across sessions. Both modes default to the production FreeDV Reporter server, `qso.freedv.org`, as confirmed by K6AQ for the official RADE V2 release. They remain incompatible over the air, so both stations must select the same mode. RADEV1 retains its limit of eight transmitted callsign characters at end of over; RADEV2 supports longer compound callsigns of up to 32 characters.

RADEV1 and RADEV2 retain independent Reporter hostname settings in Settings. Existing RADEV2 settings using exactly the former default, `reporter-radev2.k6aq.net`, are automatically changed to `qso.freedv.org` and saved. Other custom hostnames, including blank values, remain unchanged. Switching modes while stopped replaces the Reporter session, even when both hostname settings match, and reporting identifies the active modem mode.

Mistuning arrows apply specifically to RADEV2. Spectrum and waterfall tuning controls remain available in both modes and in both Independent and Notebook workspaces. Themes, Reporter, Callsign Watchlist, and native RADE text and callsign functionality remain available.

Upstream PR #1664 replaced RADEV1 with RADEV2; this W2MWS implementation retains both modes. See the [user manual](USER_MANUAL.md#freedv-radev1-and-radev2) for operating guidance and [integration notes](docs/RADEV2-integration.md) for implementation details.

Published W2MWS.26 introduced the unified dual-mode client. Stable releases
through `.25` were RADEV1-only; the former experimental stream ended at `.15`.

### Upgrading and coexistence

The unified Windows installer retains the stable **FreeDV W2MWS** identity and
is intended to update that installation. It does not automatically remove the
separate experimental Windows product. Stable and experimental applications
already share configuration storage; multiple running copies can overwrite one
another's settings (last save wins). Multiple macOS app copies also share
settings. Close other copies and back up the complete configuration and shared
last-used-profile state before upgrading. Explicit profiles separate settings
files, but not that shared profile-selection state.

See [configuration, backups and upgrade guidance](USER_MANUAL.md#multiple-configurations)
for platform paths, profile options and the distinction between source-derived
upgrade expectations and installer/runtime checks still to perform.

### Historical releases

The following descriptions record the separate streams before consolidation.
They do not restrict waveform support in the unified client.

### Published Stable .25

Stable release `v3.0-dev-W2MWS.25` (application version
`3.0.0-dev-W2MWS.25`) follows `.24`. It incorporates upstream `v3.0-dev` through
`22155a3c`, integrated at W2MWS stable commit `3196e355`. That published stable release was
RADEV1-only; RADEV2 was available separately in experimental releases. Version
`.22` was intentionally skipped between `.21` and `.23` to maintain the
established numbering offset between stable and RADEV2 experimental releases.

This release integrates public RADE speech APIs and updated fixed backend,
RADE, RNNoise and Opus dependencies; checked modem initialization and lifecycle
handling; configurable Hamlib serial handshaking; improved transmit timeout
handling; audio device and rig-controller lifetime improvements; and Linux
installation and dependency packaging improvements. It retains wxWidgets 3.4.0,
the W2MWS Cocoa geometry correction, and existing W2MWS features.

These source changes do not establish that outstanding tester-reported modem
shutdown crashes, USB audio errors, COM6 errors, the underlying Hamlib protocol
error or missing macOS SNR labels are fixed. No new measured performance
improvement or runtime validation of this integration is claimed. See the
[user manual release notes](USER_MANUAL.md#w2mws-stable-.25).

Release production retains automatic Windows/Linux CI, locally built and
validated universal macOS installers, and the existing release assembly,
checksums and provenance requirements. Optional manually dispatched hosted
macOS builds remain available.

### Published Experimental RADEV2 .15

Experimental release `v3.0-dev-W2MWS-radev2.15` (application version
`3.0.0-dev-W2MWS-radev2.15`) follows `.14`. It incorporates upstream `v3.0-dev`
through `22155a3c`, via the integrated W2MWS stable branch at `3196e355` and the
experimental merge at `11f2c71c`.

This release integrates public RADE speech APIs and updated fixed backend,
RADE, RNNoise and Opus dependencies; checked modem initialization and lifecycle
handling for both modes; configurable Hamlib serial handshaking; improved
transmit timeout handling; audio device and rig-controller lifetime improvements;
and Linux installation and dependency packaging improvements. It retains
wxWidgets 3.4.0, the W2MWS Cocoa geometry correction, and existing W2MWS features.

These source changes do not establish that outstanding tester-reported modem
shutdown crashes, USB audio errors, COM6 errors, the underlying Hamlib protocol
error or missing macOS SNR labels are fixed. No new measured performance
improvement or runtime validation of this integration is claimed. See the
[user manual release notes](USER_MANUAL.md#w2mws-radev2-experimental-.15).

Release production retains automatic Windows/Linux CI, locally built and
validated universal macOS installers, and the existing release assembly,
checksums and provenance requirements. Optional manually dispatched hosted
macOS builds remain available.

## Relationship to FreeDV

FreeDV is an open-source digital voice system for HF radio developed by the FreeDV community.

This repository builds upon that work. The intent of this fork is to experiment with user-interface improvements and additional operator tools while continuing to track upstream FreeDV development.

Where practical, generally useful fixes and improvements may be suitable for contribution back to the upstream project.

### Official FreeDV Resources

- [FreeDV Website](https://freedv.org/)
- [Official FreeDV GUI Repository](https://github.com/freedv/freedv-gui)
- [FreeDV GUI User Manual](USER_MANUAL.md)

## Building

The original FreeDV GUI build instructions have been retained in:

**[BUILDING.md](BUILDING.md)**

Those instructions cover Linux, Windows cross-compilation, macOS, audio driver selection, installation, and profile-guided optimization.
The reviewed W2MWS production process is documented in [Unified release preparation](docs/RELEASING.md).

Upstream localization also requires gettext to compile translation catalogs. Install `gettext` with the build dependencies on Linux and macOS (using apt, dnf, MacPorts, or Homebrew), and include it in Windows cross-compilation environments. macOS application bundles package translations in their Resources directory.

## Radio integrations

FreeDV integrations with particular radios (e.g. Flex and KA9Q) are maintained and released in the separate [FreeDV integrations repository](https://github.com/tmiw/freedv-integrations).

## Testing

The `wav` directory contains modulated audio test files for FreeDV (see the [User Manual](USER_MANUAL.md)).

### Distribution packaging

The default W2MWS release build uses bundled dependencies and a fixed backend
revision. Linux installation also installs bundled librade and sets an
installation RPATH; manuals are installed in `share/doc/freedv-gui`.
The .27 dual-mode compatibility profile requires the verified bundled backend
and its two-file V1 EOO receive-hook patch. System/shared backend and
`FREEDV_SYSTEM_DEPS` configurations currently fail closed because an equivalent
installed hook interface and binary have not been approved. See the
[dependency integration notes](docs/RADEV2-integration.md) for exact revisions,
patch provenance and license distribution requirements.

## Releases

### Stable W2MWS

[Download the latest stable W2MWS release](https://github.com/msteele999/freedv-gui/releases/latest)

### Historical experimental releases

[Browse archived RADEV2 experimental releases](https://github.com/msteele999/freedv-gui/releases?q=radev2&expanded=true).
The dedicated stream ended at `.15`. RADEV2 operation is included alongside
RADEV1 since unified `.26`; a separate experimental
installation is not required by the unified implementation.


Published release notes describe the validation performed for each snapshot.
The `.27` preparation is unreleased and does not establish completed validation.

They should not be confused with official FreeDV releases distributed by the FreeDV project.

Release notes will identify the integrated features and the upstream development baseline used for each release.

## Project Status

This fork is under active development. The primary `w2mws` branch is preparing
production-versioned, dual-mode `.27` following published `.26`. Historical
releases and their evidence remain available; no completed validation of this
new integration is claimed. Release production retains automatic dual-mode
Windows/Linux CI, local universal macOS builds with Native-validator-v6 for .28 (historical .27 uses v5),
approval-gated automation and draft-only assembly followed by manual publication.

## License and Attribution

This project is derived from the FreeDV GUI project and retains the licensing and attribution requirements of the upstream project and its included dependencies.

See the repository license files and third-party documentation for details.

FreeDV and the original FreeDV GUI project are the work of their respective developers and contributors.
