# Phase 28C: backend and Reporter compatibility

This is the source integration record following Phase 28B at `8b1fb553`.
No application builds or regression tests were executed during this phase.
Phase 28C left version and release contracts unchanged. Phase 28E now prepares
3.0.1-W2MWS.28 and a separate v6 contract, preserving historical acceptance.
This intermediate tree remains **not release eligible** pending the approved
documentation, regression, application CI and native validation phases.

## Immutable source and patch provenance

| Input | Approved identity |
| --- | --- |
| Backend repository | https://github.com/freedv/freedv-backend |
| Backend base | `01468cc4dc58e8a07af1451ae51c0504f085f27b` |
| Previous .27 backend base (historical only) | `43761e38920012c790c4941e39e1b0b2a2cefd59` |
| RADE source override | `9d7a950dd6139d3a054a57a98aa19fae52471f6c` |
| EOO patch | `cmake/BackendV1EooCallback.patch` |
| EOO patch SHA256 | `37974508fdd5cff011230fb69a36160f075e2dbd5600ecf68063f9188aec037a` |
| RADEReceiveStep.h original LF SHA256 | `92ca3a7500addae12860b77d293435cedd0e87a8c9e23b600306116f490464db` |
| RADEReceiveStep.h patched LF SHA256 | `68ec989cf1a828047a24e5d960fda3bc62381c369f028071ee2876c7d0522440` |
| RADEReceiveStep.cpp original LF SHA256 | `ef5d3a8f2f15b99a58ab03a79dc7a243d71c0dd98c4e96b15a9223df9e9afe4c` |
| RADEReceiveStep.cpp patched LF SHA256 | `bfb4c3c13c80320bf7caf167d7184aa6885b6ecd4a66f548501adaacb4614367` |
| GUI Reporter test server | `d4f77fb0a125425d7fcd8d592ac2c4764e87f511` |
| Test server repository | https://bitbucket.org/tmiw/freedv-reporter.git |
| Test protocol version | `2` |

Backend commit 01468cc4 adds optional containing-mode reporting and callbacks.
Its only changes from the previous pin are the reporting protocol, Reporter
implementation/header and Reporter tests. Both receive-hook source files remain
identical to the old base; the exact two-file EOO patch and postimages are retained.
RADE, RNNoise, Opus, wxWidgets and all unrelated production dependencies are unchanged.

The legacy GUI-owned RADEV1 codec and its provenance remain unchanged. Its origin
is still backend `b574f82b62d8e09a4213b9e83ee65ccc76b2b273`, not the new backend.
Its notices, encoding, eight-character callsigns and EOO padding are preserved.
RADEV2 continues to use official backend text processing. The waveforms are not
interoperable over the air and containing-mode metadata does not change that.

## Build-time verification and cache policy

`cmake/BuildFreeDVBackend.cmake` rejects a cached or overridden backend pin other
than the exact approved revision. Source selection is verified before adding the
backend subdirectory. The patch verifier checks Git HEAD, rejects unexpected
tracked/untracked changes and file-mode/rename changes, and allows only the two
approved receive files. Both must be entirely pristine or entirely patched at
exact LF-canonical hashes; mixed or altered states fail without resetting sources.

Forward check/application occurs only for pristine files; exact postimages and
reverse applicability are checked even for already-patched sources. CRLF checkout
differences are allowed consistently, while canonical hashes still reject every
other source change. No one-time stamp bypasses checks on repeated configuration.
The generated `w2mws-backend-provenance.txt` already records the new base, patch
identity, raw and LF result hashes and verified RADE source identity; its format
is unchanged. The table above records expected source declarations, not evidence
that any user's dependency cache was populated or compiled at these revisions.

Installed/shared/system-backend options remain rejected: an unpatched library
cannot prove the private V1 observer ABI. RADE is populated at the approved Git
revision with required WAV fixtures and supplied through the backend source
override. Stale source/binary overrides and dirty RADE populations fail closed.
Use a new build directory or explicitly preserved compatible sources; this phase
never resets, cleans or upgrades existing caches automatically.

The required-header checks now also demand `TxUpdateWithContainingModeFn` and
`setOnTransmitUpdateWithContainingModeFn`. These are configure-time diagnostics;
they are not a substitute for exact source identity or matching linked binaries.
The backend class layout changes, so older installed backend binaries are not
interchangeable with the new source API.

## Reporter ownership and presentation

The data model registers the extended TX callback and unregisters that exact
callback before replacement. Backend callback setters and invocation hold its
object mutex, so removing a callback waits for an invocation already in flight.
The callback moves owned strings, including containing-mode metadata, into the
model's mutex-protected queue. No pointer into a backend JSON payload is retained.
GUI mutation happens through the existing queued-action drain and model lock.

On mode/server replacement, MainFrame detaches the old model with discardPending,
clears old queued data and rows, and creates the new Reporter object/session.
This remains necessary even when both configured hostnames match. Callback removal
completes before queue discard; new callbacks attach to the replacement object.
Network reconnect clears and replays the station model through the existing
connect/disconnect callbacks. Watchlist synchronization and Commit after queued
actions remain unchanged, including reentrant-drain handling in ActionQueue.h.

The raw protocol mode remains RADEV1 or RADEV2. Only the displayed TX-mode field
adds a nonempty suffix, for example `RADEV1 (NBeeTV)`. A report without the optional
field clears an old suffix. The backend maps missing/non-string metadata to an
empty string. Empty outgoing strings are omitted because the server rejects an
explicit empty containing_mode. Existing calls keep their legacy callback/API
behavior; extended callbacks take precedence rather than causing double delivery.

Sorting and text filters use the displayed mode, so carrier-only updates must
invalidate the cell, reorder the rows, and re-evaluate hidden/visible matches.
Filtering a row never removes its Watchlist session. Neither wrapper labels nor
filters change modem selection, outgoing waveform identity or saved settings.

## Carrier-only broadcasts: upstream correction adopted

The current immutable test-server pin is
`d4f77fb0a125425d7fcd8d592ac2c4764e87f511`, incorporating the submitted
carrier-only change-detection correction and regression tests. Its parent,
`0eeae81543087b135435117e21f3e64e7727a950`, stored carrier changes but did not
broadcast them unless waveform or TX state also changed. The new comparison
includes old/new containing_mode before assignment, including omission for
clearing, while retaining duplicate suppression and hidden-station guards.

The two changed upstream files, `freedv-reporter.py` and
`tests/test_containing_mode.py`, match the Phase 28C.2 submission byte-for-byte.
No temporary server patch or synthetic event injection is used. Mooneer's
production deployment confirmation is user-supplied; this source coordination
performs no production connection, regression run or deployment verification.
Existing cached test checkouts still must match the exact new pin with clean
tracked files; they are never reset automatically.

## Regression sources and remaining execution

The already registered `containing_mode` GUI scenario now runs with both selected
modes. It covers initial replay, absent metadata, genuine carrier-only arrival,
replacement and clearing without changing waveform or TX state; mode-column
reordering and equal-mode filtering of hidden/visible rows; original TX-edge and
duplicate-report coverage; Watchlist listed/history persistence, transport replacement and server restart with
fresh station SIDs. A test-only relay generation counter observes replacement TCP
connections without depending on briefly seeing zero live connections. It is not
by itself evidence of successful Socket.IO/application recovery: the scenario also
requires fresh GUI data and post-reconnect carrier-only replacement/clearing.
Watchlist membership remains Listed when a carrier filter hides the row.

`mode_specific_servers` additionally sends containing metadata before/after server
replacement and checks that old-server suffixes never enter the selected server's
row. Existing shared-endpoint mode-identity, Watchlist, sorting/filtering and all
other registered scenarios remain. Pinned backend Reporter tests cover extended
and legacy callbacks, malformed/missing metadata and outgoing cache clearing.

Required next validation: compile all applicable platforms; execute the expanded
GUI scenarios, existing Watchlist/mode/session tests and backend Reporter tests;
exercise fresh/repeated/stale/partial dependency states and sanitizers. Static
source and patch checks in Phase 28C are not regression execution or runtime proof.

Historical .27 provenance, validator v5, v4 compatibility and release fixtures are
not relabeled. Phase 28E introduces new profile/trust pin/schema changes; a new candidate
requires newly built and validated artifacts, not renamed .27 evidence.
