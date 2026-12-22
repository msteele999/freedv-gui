# W2MWS.27 Phase 27B: controlled upstream source integration

Historical phase record: deferrals and identities below describe Phase 27B.
For the current .27 architecture and validation requirements, see
[dual-mode integration](../RADEV2-integration.md) and
[release preparation](../RELEASING.md). Phases 27C–27E subsequently implemented
the backend compatibility, production identity and v5 release contract.

Foundation: `610795b782161f7cf9cb057d3cc1a9a39f89c1cd` (`w2mws`).
Incoming parent: `1911b9784cb6c30014b01bbd1c520ba0d50c1bdf`.
Previous common upstream base: `9980439b5e28546099c63e7286c0cfa8fef747fe`.

This merge preserves upstream ancestry without adopting upstream's V2-only
product policy. The backend transition is explicitly deferred to Phase 27C.
Release identity remains W2MWS.26 until the separate version preparation phase.
No build, application test or runtime validation was performed in Phase 27B.

## Incorporated independently of the backend transition

- Settings Test PTT reuses the connected controller while the modem is running,
  rather than opening a second connection to an already owned radio/serial port.
  It refuses unsaved PTT-setting changes and testing during transmission; it uses
  the existing cancellation, controller ownership and callback gate mechanisms.
- Settings notebook pages scroll when necessary. Fitting and running-note layout
  preserve access to controls, including Test PTT, on smaller displays.
- Reporter highlight-only changes no longer request a complete text-width refit.
  Changed-row notifications suspend autosizing first; Cocoa still receives its
  required column relayout. Watchlist, theme colors and QSY logic are retained.
- The upstream running-session Hamlib and serial PTT GUI scenarios are registered
  alongside every existing W2MWS scenario. No existing assertion is removed.
- The exact upstream RADEV2 waveform fixture is added beside the retained V1 WAV.

## Existing W2MWS implementations retained

The foundation already contains dual-mode throwaway-instance warmup, RX gap
resetting, microphone-tail limiting, FIFO-sized EOO waits, starvation diagnostics,
mode/session-aware reporting and compound V2 text. Retain these implementations;
do not duplicate the upstream single-mode equivalents.

The following remain unchanged from the foundation: RADEV1 default/persistence,
independent Reporter settings, both current text codecs and pipeline factories,
CAT/QSY/sideband/restoration protections, TX/EOO/VOX protections, themes/HiDPI,
Independent and Notebook workspaces, Watchlist, WASAPI initialization, Setup
Wizard, embedded release notes, installation/configuration identities, all
producer/release workflows, native macOS automation and the validator contract.
The README already contains upstream's separate radio-integrations repository link.

## Explicit deferrals and exclusions

- Backend 2.0.0 and RADE 2.0.0: Phase 27C. Keep backend
  `b574f82b62d8e09a4213b9e83ee65ccc76b2b273` and transitive RADE
  `28d4483acf7e4926a198b55d4efe1727d1b8dec5`, including strict pin guards.
- Official V2 text/pipeline adoption, V1 compatibility codec, EOO receive hook,
  new backend text slip tracking and dependency TCP fixes: require that dependency
  transition. No temporary stubs, API shims or disabled features are introduced.
- Upstream V2-only identity, mode tests, waveform replacement, streamed-callsign
  timing assumptions and loss-reference changes: retain the existing dual-mode
  versions and mode-bound reference provenance/acceptance criteria.
- Optional center-frequency UI, frequency tooltips and their associated Reporter
  click/hover changes: deferred together. Retain visible sideband information and
  W2MWS QSY routing. Do not introduce automatic frequency migration.
- GNU MinGW toolchain/runtime/wx iostream/OmniRig warning changes: excluded from
  this phase, including automatically merged build-system changes.
- Production version/tag/expiration transition and release-counter increment:
  deferred. Keep current metadata and all historical identities unchanged.
- Generated manuals and translation catalogs: retain foundation versions rather
  than importing V2-only instructions or strings for deferred controls. Final
  documentation reconciliation/regeneration belongs to a later phase.
- Remaining V2-specific GUI/test substitutions and verification-report additions
  are not substituted for current stronger dual-mode assertions, helper pins,
  diagnostics, sanitizer exit-status policy or release gates.
- Callsign Watchlist appearance changes are out of scope.

## Phase 27C follow-up

Implement the approved GUI-owned namespaced V1 QPSK EOO codec and tracked minimal
backend receive-hook patch. Use official backend TX/RX and V2 text, preserve
session ownership/reset/cleanup, and prove V1 interoperability and V2 migration
through dedicated regression coverage. Bind dependency base commits, patch hashes
and resulting source hashes explicitly. The external validator must not be
weakened or changed as part of this source-only merge.

## Incoming-file resolution ledger

Every incoming path was reviewed against both parents. "Retained foundation"
means the merge selects the existing working dual-mode implementation; it does
not imply that all upstream changes in that file were adopted. The original Git
merge reported 39 textual conflicts plus the binary PDF conflict. Automatically
merged changes were also returned to the foundation unless explicitly listed.

| Incoming file | Phase 27B resolution |
| --- | --- |
| `.github/workflows/cmake-linux.yml` | Retained foundation; see preservation/deferral categories above. |
| `.github/workflows/cmake-macos.yml` | Retained foundation; see preservation/deferral categories above. |
| `.github/workflows/cmake-windows.yml` | Retained foundation; see preservation/deferral categories above. |
| `.github/workflows/rade-loss-baseline.yml` | Retained foundation; see preservation/deferral categories above. |
| `.github/workflows/windows-audio-test.yml` | Retained foundation; see preservation/deferral categories above. |
| `CMakeLists.txt` | Retain all policy/identity; add two PTT scenario registrations. |
| `README.md` | Retained foundation; see preservation/deferral categories above. |
| `USER_MANUAL.html` | Retained foundation; see preservation/deferral categories above. |
| `USER_MANUAL.md` | Retained foundation; see preservation/deferral categories above. |
| `USER_MANUAL.pdf` | Retained foundation; see preservation/deferral categories above. |
| `cmake/BuildFreeDVBackend.cmake` | Retained foundation; see preservation/deferral categories above. |
| `cmake/BuildWxWidgets.cmake` | Retained foundation; see preservation/deferral categories above. |
| `cmake/GetDependencies.cmake.in` | Retained foundation; see preservation/deferral categories above. |
| `cross-compile/freedv-mingw-gcc-x86_64.cmake` | Retained foundation; see preservation/deferral categories above. |
| `po/README.md` | Retained foundation; see preservation/deferral categories above. |
| `po/freedv.pot` | Retained foundation; see preservation/deferral categories above. |
| `po/lv.po` | Retained foundation; see preservation/deferral categories above. |
| `po/pt_BR.po` | Retained foundation; see preservation/deferral categories above. |
| `po/sv.po` | Retained foundation; see preservation/deferral categories above. |
| `src/CMakeLists.txt` | Retained foundation; see preservation/deferral categories above. |
| `src/config/ReportingConfiguration.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/config/ReportingConfiguration.h` | Retained foundation; see preservation/deferral categories above. |
| `src/config/test/ReportingFrequencyListTest.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/defines.h` | Retained foundation; see preservation/deferral categories above. |
| `src/freedv_interface.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/freedv_interface.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/MsgListPopup.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/MsgListPopup.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/plot.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/plot.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/plot_spectrum.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/plot_spectrum.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/plot_waterfall.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/controls/plot_waterfall.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/dialogs/dlg_options.cpp` | Integrate running-session PTT and scrolling/fitting only. |
| `src/gui/dialogs/dlg_options.h` | Declarations for running-session PTT and notebook fitting. |
| `src/gui/dialogs/dlg_setup_wizard.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/dialogs/freedv_reporter.cpp` | Integrate highlight relayout only; preserve custom interactions. |
| `src/gui/dialogs/freedv_reporter.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/util/Callsign.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/util/Callsign.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/util/CallsignEntry.h` | Retained foundation; see preservation/deferral categories above. |
| `src/gui/util/test/CallsignTest.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/main.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/main.h` | Retained foundation; see preservation/deferral categories above. |
| `src/mistune_state.h` | Retained foundation; see preservation/deferral categories above. |
| `src/ongui.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/pipeline/CMakeLists.txt` | Retained foundation; see preservation/deferral categories above. |
| `src/pipeline/ResetAfterGapStep.h` | Retained foundation; see preservation/deferral categories above. |
| `src/pipeline/TxRxThread.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/pipeline/TxRxThread.h` | Retained foundation; see preservation/deferral categories above. |
| `src/pipeline/test/FreeDVInterfaceTest.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/pipeline/test/ResetAfterGapStepTest.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/pipeline/test/TxRxThreadTest.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/rig_control/omnirig/CMakeLists.txt` | Retained foundation; see preservation/deferral categories above. |
| `src/test_agent.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/topFrame.cpp` | Retained foundation; see preservation/deferral categories above. |
| `src/topFrame.h` | Retained foundation; see preservation/deferral categories above. |
| `test/GeneratePGOProfiles.ps1` | Retained foundation; see preservation/deferral categories above. |
| `test/RadeVerificationReport.ps1` | Retained foundation; see preservation/deferral categories above. |
| `test/TestFreeDVFullDuplex.ps1` | Retained foundation; see preservation/deferral categories above. |
| `test/TestFreeDVRadeLoss.ps1` | Retained foundation; see preservation/deferral categories above. |
| `test/TestFreeDVReporting.ps1` | Retained foundation; see preservation/deferral categories above. |
| `test/freedv-ctest-loss.conf.tmpl` | Retained foundation; see preservation/deferral categories above. |
| `test/freedv-ctest-reporting.conf.tmpl` | Retained foundation; see preservation/deferral categories above. |
| `test/generate_pgo_profiles.sh` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/README.md` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/freedvtest/audio.py` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/freedvtest/reporter.py` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/test_log_qso.py` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/test_main_window.py` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/test_plots.py` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/test_reporter.py` | Retained foundation; see preservation/deferral categories above. |
| `test/gui/test_rig_control.py` | Add upstream running-session PTT scenario; retain existing tests. |
| `test/gui/test_serial_ptt.py` | Add upstream running-session PTT scenario; retain existing tests. |
| `test/gui/test_settings.py` | Retained foundation; see preservation/deferral categories above. |
| `test/hamlibserver.py` | Already absent at foundation; do not reintroduce. |
| `test/rade_verification_report.md.in` | Retained foundation; see preservation/deferral categories above. |
| `test/rade_verification_report.py` | Retained foundation; see preservation/deferral categories above. |
| `test/rade_verification_report.sh` | Retained foundation; see preservation/deferral categories above. |
| `test/test_rade_loss.sh` | Retained foundation; see preservation/deferral categories above. |
| `test/test_rade_reporting.sh` | Retained foundation; see preservation/deferral categories above. |
| `test/test_rade_verification_report.py` | Retained foundation; see preservation/deferral categories above. |
| `test/test_ut_recording.sh` | Retained foundation; see preservation/deferral categories above. |
| `test/test_zeros.sh` | Retained foundation; see preservation/deferral categories above. |
| `test/virtual_audio_common.sh` | Retained foundation; see preservation/deferral categories above. |
| `wav/all_radev1.wav` | Retain byte-for-byte; reject upstream deletion. |
| `wav/all_radev2.wav` | Add exact incoming binary; do not remove V1. |

## Validation boundary

Static inspection only: changed Python syntax, scenario registration, exact
preservation of deferred/protected files, waveform object identities, conflict
markers, file modes, line endings and both Git whitespace checks. No CMake
configuration, compilation, application tests or release operations.

The merged Settings and Reporter changes still require cross-platform runtime
validation, particularly Cocoa/GTK layout and PTT cancellation/handover. No
unmeasured performance improvement or tester-reported defect resolution is claimed.
