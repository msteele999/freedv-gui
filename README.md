# FreeDV GUI — Enhanced Client

This repository is a personal development fork of the [FreeDV GUI](https://github.com/drowe67/freedv-gui) project, focused on modernizing the user interface and exploring additional capabilities for digital voice operation.

It is based on the upstream FreeDV `v3.0-dev` development branch and retains the underlying FreeDV functionality while adding experimental and user-focused enhancements.

> **Important:** This is an independent fork and is not an official FreeDV release. For official FreeDV software, documentation, downloads, and support, visit [freedv.org](https://freedv.org/) and the [official FreeDV GUI repository](https://github.com/drowe67/freedv-gui).

## Community & Support

Join the [FreeDV W2MWS Groups.io community](https://groups.io/g/FreeDV-W2MWS) for release announcements, testing feedback, questions, and discussion about this fork.

Download the latest builds from [GitHub Releases](https://github.com/msteele999/freedv-gui/releases).

View [release download statistics](RELEASE-STATISTICS.md).

## What's Different in This Fork?

The primary `w2mws` branch is integrating RADEV1 and RADEV2 support while retaining
its modernized user interface, FreeDV Reporter and Callsign Watchlist. This is an
unreleased branch integration, not a newly published stable release.

## Discontinuation of Decoded Speech (Speech-to-Text)

**Decoded Speech transcription has been permanently discontinued.** Its processor and memory requirements, compatibility concerns with older processors, and limited community adoption led to this decision.

Controlled Windows benchmarks demonstrated approximately **96% lower application CPU utilization during RADEV1 voice decoding** after removing the transcription engine. The previous implementation incurred significant processing overhead even when the Decoded Speech window was closed.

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

## Controlled Branch Integration (Unreleased)

W2MWS.26 is the eventual unified stable release target and has not been released.
This phase preserves the existing shared configuration, defaults new selections
to RADEV1, and retains valid saved selections. Final branding, installer identity,
upgrade guidance and release preparation are separate reviewed phases. Existing
experimental identity overrides have not yet been reconciled.

### Published Stable .25

Stable release `v3.0-dev-W2MWS.25` (application version
`3.0.0-dev-W2MWS.25`) follows `.24`. It incorporates upstream `v3.0-dev` through
`22155a3c`, integrated at W2MWS stable commit `3196e355`. Stable remains
RADEV1-only; RADEV2 is available separately in experimental releases. Version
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

The integrated implementation supports both RADEV1 and RADEV2. Select the mode while the modem is stopped; the selection persists across sessions. Both modes default to the production FreeDV Reporter server, `qso.freedv.org`, as confirmed by K6AQ for the official RADE V2 release. They remain incompatible over the air, so both stations must select the same mode. RADEV1 retains its limit of eight transmitted callsign characters at end of over; RADEV2 supports longer compound callsigns of up to 32 characters.

RADEV1 and RADEV2 retain independent Reporter hostname settings in Settings. Existing RADEV2 settings using exactly the former default, `reporter-radev2.k6aq.net`, are automatically changed to `qso.freedv.org` and saved. Other custom hostnames remain unchanged. Switching modes while stopped replaces the Reporter session, even when both hostname settings match, and reporting identifies the active modem mode.

Mistuning arrows apply specifically to RADEV2. Spectrum and waterfall tuning controls remain available in both modes and in both Independent and Notebook workspaces. Themes, Reporter, Callsign Watchlist, and native RADE text and callsign functionality remain available.

Upstream PR #1664 replaced RADEV1 with RADEV2; this W2MWS implementation retains both modes. See the [user manual](USER_MANUAL.md#freedv-radev1-and-radev2) for operating guidance and [integration notes](docs/RADEV2-integration.md) for implementation details.

Published stable releases through `.25` provide RADEV1 operation; this unreleased integration retains both modes.

## Relationship to FreeDV

FreeDV is an open-source digital voice system for HF radio developed by the FreeDV community.

This repository builds upon that work. The intent of this fork is to experiment with user-interface improvements and additional operator tools while continuing to track upstream FreeDV development.

Where practical, generally useful fixes and improvements may be suitable for contribution back to the upstream project.

### Official FreeDV Resources

- [FreeDV Website](https://freedv.org/)
- [Official FreeDV GUI Repository](https://github.com/drowe67/freedv-gui)
- [FreeDV GUI User Manual](USER_MANUAL.md)

## Building

The original FreeDV GUI build instructions have been retained in:

**[BUILDING.md](BUILDING.md)**

Those instructions cover Linux, Windows cross-compilation, macOS, audio driver selection, installation, and profile-guided optimization.

Upstream localization also requires gettext to compile translation catalogs. Install `gettext` with the build dependencies on Linux and macOS (using apt, dnf, MacPorts, or Homebrew), and include it in Windows cross-compilation environments. macOS application bundles package translations in their Resources directory.

## Radio integrations

FreeDV integrations with particular radios (e.g. Flex and KA9Q) are maintained and released in the separate [FreeDV integrations repository](https://github.com/tmiw/freedv-integrations).

## Testing

The `wav` directory contains modulated audio test files for FreeDV (see the [User Manual](USER_MANUAL.md)).

### Distribution packaging

The default W2MWS release build uses bundled dependencies and a fixed backend
revision. Linux installation also installs bundled librade and sets an
installation RPATH; manuals are installed in `share/doc/freedv-gui`.
Distribution packagers may use `-DFREEDV_SYSTEM_DEPS=ON` and
`-DFREEDV_USE_SYSTEM_BACKEND=ON` for compatible installed dependencies.
The backend must provide the public RADE speech API and Reporter sideband,
QSY and refusal APIs. These options are separate from our bundled releases.

## Releases

### Stable W2MWS

[Download the latest stable W2MWS release](https://github.com/msteele999/freedv-gui/releases/latest)

### Experimental RADEV2

**RADEV2 is experimental and intended for testing.** Receive-audio intelligibility and other issues are still under investigation.

[Find the latest RADEV2 test release](https://github.com/msteele999/freedv-gui/releases?q=radev2&expanded=true)

The RADEV2 link displays matching releases. Select the highest numbered RADEV2 version and download its test ZIP.


Tagged releases from this repository represent tested snapshots of this enhanced fork.

They should not be confused with official FreeDV releases distributed by the FreeDV project.

Release notes will identify the integrated features and the upstream development baseline used for each release.

## Project Status

This fork is under active development. The primary `w2mws` branch is undergoing controlled dual-mode integration for a future `.26` release. Published `.25` and RADEV2 `.15` remain historical releases; no completed validation of this new integration is claimed.

## License and Attribution

This project is derived from the FreeDV GUI project and retains the licensing and attribution requirements of the upstream project and its included dependencies.

See the repository license files and third-party documentation for details.

FreeDV and the original FreeDV GUI project are the work of their respective developers and contributors.
