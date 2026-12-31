# What's New in FreeDV W2MWS.28

## FreeDV 3.0.1, with Both RADE Modes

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

## Upgrading

Back up your configuration and close other W2MWS copies before upgrading.
Existing product, installation and configuration locations are retained.
The previous experimental installation is not automatically removed.
Outstanding shutdown, USB audio, Hamlib protocol and missing macOS SNR-axis-label
reports are not declared resolved. Both-mode CI, native runtime testing and
complete installer validation remain release gates.

## Thank You

Thank you to everyone who has tested the W2MWS client, provided feedback and helped improve FreeDV.

73,
Mark — W2MWS
