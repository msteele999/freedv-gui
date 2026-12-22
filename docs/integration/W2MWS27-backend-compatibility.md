# W2MWS.27 Phase 27C: backend and dual-mode text compatibility

Historical phase record: counters, deferrals and unexecuted checks below
describe the Phase 27C checkpoint. Phases 27D/E subsequently implemented
production .27 identity and a separate v5 release contract. Current guidance is
in [dual-mode integration](../RADEV2-integration.md) and
[release preparation](../RELEASING.md); later regression results do not establish
application compilation or native runtime qualification.

Starting checkpoint: `54ae036a2dcfebf60e53475ac5c3e00b82ae8294` on `w2mws`.
**Intermediate source preparation only; not release eligible.** No application
build, CMake configuration, test suite, native validation or CI dispatch was run.
Phase 27B PTT, Settings and Reporter improvements are retained.

## Dependencies and exact patch identity

- Backend 2.0.0: `43761e38920012c790c4941e39e1b0b2a2cefd59`.
- RADE 2.0.0: `9d7a950dd6139d3a054a57a98aa19fae52471f6c`.
- EOO callback patch SHA256: `37974508fdd5cff011230fb69a36160f075e2dbd5600ecf68063f9188aec037a`.
- RNNoise, Opus, wxWidgets and unrelated dependencies retain their approved pins.
- No separately maintained backend fork and no direct edits to existing populated
  dependency sources or build directories.

Backend 2.0.0 declares a mutable RADE release tag. The GUI populates a standalone
Git checkout at the approved commit, verifies HEAD and cleanliness, and supplies
it through the backend's existing RADE_C_URL directory override. ExternalProject
copies it to the existing nested rade_src layout. This avoids modifying a third
backend file. GitHub's commit archive was inspected and rejected for this use:
export-ignore omits tracked WAV fixtures, including wav/all.wav. No archive is
used in the implemented build. The additional Git source population/copy costs
cache space; its native build behavior remains to be validated.

The GUI verifies the backend HEAD and all tracked modifications before backend
configuration. Only the two receive-hook files may differ, and both must have
the exact pristine or exact patched LF-canonical hashes. Mixed/partial states,
other tracked changes, unexpected untracked files and mode changes fail closed.
Patch bytes are SHA256-bound. Forward/application/reverse operations consistently
allow checkout whitespace differences, but source/result hash checks permit only
CRLF versus LF differences. Raw and canonical result hashes and base/patch/RADE
identities are written to w2mws-backend-provenance.txt. Repeated configuration
rechecks all evidence; it does not rely on a one-time patch stamp.

Use a fresh build directory. Stale pins, source overrides and prebuilt RADE are
rejected. Installed/shared backends and FREEDV_SYSTEM_DEPS currently fail closed:
there is no approved proof of a matching installed hook ABI/binary. This is an
explicit compatibility-profile limitation, not an assertion that installed
backend 2.0.0 already supports the hook.

## Codec, integration and ownership

Seven legacy files derive from backend
`b574f82b62d8e09a4213b9e83ee65ccc76b2b273`, with original and resulting hashes
in src/pipeline/radev1/provenance.json. Original Mooneer Salem two-condition
BSD-style notices are retained in every file and the binary redistribution
notice is installed alongside the manuals and included in macOS bundle Resources. Header guards, opaque V1 handle,
C entry points and LDPC namespace are isolated from official V2 symbols.

Valid V1 encoding/decoding retains eight-character handling, CRC, six-bit
characters, LDPC(112,56), QPSK interleaving/mapping and known EOO padding. New
input guards reject null/short buffers and nonfinite/zero-energy input before
normalization; explicit float-pair reads avoid legacy struct aliasing.

Both modes use official RADETransmitStep/RADEReceiveStep. V1 supplies no official
text handle; its optional EOO observer receives borrowed floats synchronously
before the next modem frame. Constructor-only callback registration is immutable,
context must outlive processing, and count is floats (legacy decoder takes half
that count as complex symbols). V2 never invokes the V1 observer.

FreeDVInterface owns modem/speech/text handles and preallocated EOO storage;
pipelines borrow them. V1 and official V2 handles are separate types. V1 encoding
runs under the existing non-realtime lifetime mutex. A single-producer/reader
triple buffer atomically exchanges ownership of complete preallocated buffers;
only the TX worker applies a pending value before official EOO generation.
Updates can coalesce but cannot tear. The worker never waits on the GUI mutex.

V1 decoding uses the startup-built immutable LDPC graph and stack scratch, plus
inherited callback/statistics snapshot spin locks. Callback registration is fixed;
production BER statistics are disabled. The reviewed decode boundary uses the
existing VERIFIED_SAFE compiler-effect mechanism, with RTSAN runtime checking
still enabled. No __rtsan_disable or REALTIME_UNSAFE annotation is added. This
static review is not a claim of completed sanitizer or hard realtime validation.

Official V2 text adds slip tracking, synchronized TX publication and maintained
combining/reassembly/reset behavior. Existing factory validation, warmup, gap
resets, mode/session reporting and TX drain/EOO/VOX safeguards remain. Stop joins
workers and destroys pipelines before closing borrowed handles/context; failed
startup and repeated cleanup remain covered by existing tests.

## Regression sources (implemented, not executed)

- RadeV1TextTest: frozen encoding and OLD-vector decoding, empty/eight-character/
  lowercase/slash/truncated text, padding, wrong CRC, null/short/negative and
  nonfinite input, recovery, concurrent complete-buffer publication/latest value.
- RadeV2TextTest: previous tests migrated to the official API; frozen pre-migration
  wire symbols in both directions, independent receivers, insertion/deletion
  slips, sync resets, malformed partial input/reset, callsign changes without
  sync loss and concurrent official TX publication.
- FreeDVInterfaceTest: original lifecycle, allocation-failure cleanup, mode/size,
  reporting, stop/concurrent-call tests retained. Added direct backend observer
  contract/V2 exclusion checks and decoding both preserved on-air WAV fixtures.
- Existing TxRxThreadTest and ResetAfterGapStepTest retain their acceptance
  criteria and cover TX-tail, EOO and bypass/resume behavior through the migrated
  production factories.
- Windows collected tests now carry both hash-verified waveform fixtures;
  missing fixtures fail rather than skip/pass.

Frozen expected values come from a separate Python protocol transcription using
the hash-verified OLD parity matrix, not the production codec under test. The
source revision, old V2 Git blob, generator and frozen output hashes are recorded
beside the fixtures. Generation produces data only; it does not run a codec or
an application test. No test regenerates its own expected values.

Limit: these are source-level protocol interoperability regressions, not an
executed old-binary comparison or OTA qualification. Actual old-release RX of
new TX, long-duration/fading interoperability, native platforms and all sanitizer
runs remain required. The test sources have not been compiled or run.

## Coordinated reference and release consumers

| Consumer | Phase 27C action / remaining work |
| --- | --- |
| cmake/BuildFreeDVBackend.cmake | New immutable identities, patch verification and source selection. |
| .github/workflows/rade-loss-baseline.yml | New RADE commit and pin selector; unchanged mode flags, corpus, Opus, clipping and acceptance methodology. Fresh references required. |
| test loss/reporting scripts and mode matrices | Retained; use fresh candidate-bound outputs, never relabel historical artifacts. |
| scripts/release/verification.py | Phase 27E: currently requires the historical RADE pin and must reject new references. |
| .github/workflows/w2mws-release.yml | Phase 27E: both local-manifest and expected-dependency blocks still require historical pins/clean source; add explicit base+patch and source-override evidence. |
| scripts/release/native_macos_release.py | Phase 27D/E: preserve orchestration, update version derivation and approved validator binding only after separate review. |
| external Native-validator-v4 | Unchanged/authoritative for its old profile; new patched backend/RADE inputs are incompatible. v5 is Phase 27E. |
| test/release/test_verification_contract.py and test_w2mws_release.py | Phase 27E: add new-profile tests without rewriting historical acceptance evidence. |
| test/release/fixtures/original_verification.py and native_v4_manifest.json | Preserve as historical evidence; do not relabel them. |
| docs/RADEV2-integration.md | Updated current source architecture. Phase 27B ledger stays historical. |

Phase 27D still owns counter/version/tag preparation and final release docs.
The counter remains 26 and all installation/configuration identities stay fixed.
Phase 27E must require the actual patched backend and RADE input/built identities,
all existing signature/architecture/closure/inventory checks, and fresh complete
native manifests. No producer acceptance threshold or release safeguard is relaxed.

## Static review and remaining risks

Git forward/reverse applicability checks and GNU patch dry-run (zero fuzz) pass
against inspected pristine 2.0.0 sources outside the repository. A temporary
reconstruction matches the declared LF-canonical postimages, including a CRLF
write by Windows Git. Codec/vector provenance and embedded Python syntax were
checked; no compiler/configuration/test suite was invoked.

Outstanding native checks include supported CMake population/copy behavior,
linker/startup wrappers on both Windows architectures, V1 callback RTSAN behavior,
V2 concurrency/slip recovery and exact backend packaging/link inputs. Repeated
configuration/partial-patch rejection are implemented fail-closed but have not
been exercised through CMake in this phase.

## Complete change inventory

- `.github/workflows/rade-loss-baseline.yml`
- `CMakeLists.txt`
- `cmake/ApplyBackendV1EooCallback.cmake`
- `cmake/BackendV1EooCallback.patch`
- `cmake/BuildFreeDVBackend.cmake`
- `cmake/CollectUnitTests.cmake.in`
- `docs/RADEV2-integration.md`
- `docs/integration/W2MWS27-backend-compatibility.md`
- `src/CMakeLists.txt`
- `src/freedv_interface.cpp`
- `src/freedv_interface.h`
- `src/pipeline/CMakeLists.txt`
- `src/pipeline/radev1/PreparedEoo.h`
- `src/pipeline/radev1/README.md`
- `src/pipeline/radev1/W2MWS-RADEV1-NOTICE.txt`
- `src/pipeline/radev1/provenance.json`
- `src/pipeline/radev1/rade_v1_text.cpp`
- `src/pipeline/radev1/rade_v1_text.h`
- `src/pipeline/radev1/v1_HRA_56_56.h`
- `src/pipeline/radev1/v1_ldpc_decode.cpp`
- `src/pipeline/radev1/v1_ldpc_decode.h`
- `src/pipeline/radev1/v1_ldpc_encode.cpp`
- `src/pipeline/radev1/v1_ldpc_encode.h`
- `src/pipeline/radev2/RADEV2ReceiveStep.cpp`
- `src/pipeline/radev2/RADEV2ReceiveStep.h`
- `src/pipeline/radev2/RADEV2TransmitStep.cpp`
- `src/pipeline/radev2/RADEV2TransmitStep.h`
- `src/pipeline/radev2/ldpc_code.h`
- `src/pipeline/radev2/rade_v2_text.cpp`
- `src/pipeline/radev2/rade_v2_text.h`
- `src/pipeline/test/FreeDVInterfaceTest.cpp`
- `src/pipeline/test/RadeV1TextTest.cpp`
- `src/pipeline/test/RadeV2TextTest.cpp`
- `src/pipeline/test/fixtures/radev1/TextGolden.h`
- `src/pipeline/test/fixtures/radev1/generate_vectors.py`
- `src/pipeline/test/fixtures/radev1/provenance.json`
