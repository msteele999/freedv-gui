# What's New in FreeDV W2MWS.27

## FreeDV 3.0.0, with Both RADE Modes

W2MWS.27 adopts FreeDV 3.0.0 production versioning and backend/RADE 2.0.0.
Unlike official FreeDV's RADEV2-only transition, W2MWS continues to offer both
RADEV1 and RADEV2 in one application. W2MWS remains an independent fork.

## Highlights

- Updated the voice-processing backend while retaining RADEV1 end-of-over
  callsigns through a legacy compatibility codec. RADEV2 now uses official
  backend text processing, including its text synchronization handling.
- Settings **Test PTT** reuses the active radio controller while receiving,
  rather than opening another connection. Save changed PTT settings first;
  testing remains unavailable during transmission.
- Settings pages scroll when space is limited, keeping controls accessible on
  smaller displays.
- Reporter highlight updates avoid unnecessary full column refits while
  retaining W2MWS themes, Watchlist and station actions.
- Updated operating, build and release documentation for production versioning
  and the native macOS validation process.

RADEV1 remains the default, with your selected mode remembered between sessions.
Change modes while stopped. RADEV1 and RADEV2 are different waveforms and cannot
communicate with each other over the air. RADEV1 carries up to eight callsign
characters at end of over; RADEV2 supports compound callsigns of up to 32
characters, which can take longer to receive. Independent Reporter settings
remain available for both modes, with `qso.freedv.org` as their default.

## Upgrading

The application version is `3.0.0-W2MWS.27`; the release tag convention is
`v3.0.0-W2MWS.27`. The development suffix is removed. Product identity,
installation locations and configuration storage are retained.

Back up your configuration and close other W2MWS copies before upgrading.
The previous experimental installation is not automatically removed.
CAT/QSY and sideband safeguards, workspaces, Watchlist, recording, playback
and voice keyer remain available. Decoded Speech transcription remains
permanently discontinued; digital voice and native RADE text are retained.

These notes describe source changes, not completed .27 qualification. No new
performance improvement, hardware-specific fix or old/new waveform
interoperability result is claimed. Both-mode runtime, installer and platform
validation remain release requirements; outstanding shutdown, USB audio,
Hamlib protocol and macOS SNR-axis-label reports are not declared resolved.

## Thank You

Thank you to everyone who has tested the W2MWS client, provided feedback and helped improve FreeDV.

73,
Mark — W2MWS
