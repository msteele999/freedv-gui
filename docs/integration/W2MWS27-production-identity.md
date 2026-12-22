# Phase 27D: production identity transition

Historical phase record: the Phase 27E inventory below records requirements
identified before that phase was implemented. Current contract/profile guidance
is in [release preparation](../RELEASING.md). Retain historical .26 evidence
unchanged; successful lightweight checks alone do not establish release eligibility.

Checkpoint: c69013118ff3bbed569145a36d394dfd0fe3f6f1 on w2mws.
Source preparation only: no configuration/build/test suite/release operation.

## Identity

Project remains 3.0.0. Counter 26 becomes 27. The empty default suffix generates
3.0.0-W2MWS.27 and v3.0.0-W2MWS.27. BuildIdentity joins optional suffixes only
when present; explicit dev builds remain representable without double hyphens.
macOS uses that same display value for its long version, 3.0.27 for its numeric
build version and unchanged 3.0.0 for its short version. The Windows numeric
convention remains 3.0.0.0. The implicit UNOFFICIAL_RELEASE definition is removed,
as upstream did; production builds have no automatic expiration. Explicit
external build flags can still enable the pre-existing expiration code.

CheckGit already conditionally joins its optional suffix/hash and writes the
clean upstream version as 3.0.0. Its generated GetFreeDVVersion consumes the
central display version. ApplicationTitle, About, logs and Reporter version
reporting already consume this generated identity; no duplicate literal is added.
AppImage's existing version-file consumer now receives the production version.
NSIS/resources keep their numeric and installation conventions. Canonical release
asset basenames remain FreeDV-W2MWS.27-windows-x86_64.exe,
FreeDV-W2MWS.27-windows-arm64.exe, FreeDV-W2MWS.27-linux-x86_64.AppImage,
FreeDV-W2MWS.27-linux-arm64.AppImage and FreeDV-W2MWS.27-macos.dmg.

Product names, executable names, directories, registry/shortcut identities,
Linux desktop/icons, org.freedv.w2mws and FreeDV/FreeDV-State configuration
locations are unchanged. Dependency sources, pins, EOO patch, dual-mode behavior,
Phase 27B functionality, acceptance criteria and producer architecture are unchanged.

The compiled release-note resource requires its heading to match the counter.
Only that heading changes to .27; body content is retained unchanged and is NOT
final .27 release notes. Phase 27F must replace/review it before release, together
with README and generated manuals. No assertion or resource check is bypassed.

## Statistics and regression sources

Classification accepts both v3.0-dev-W2MWS.N and v3.0.0-W2MWS.N as stable.
Historical experimental matching and all aggregation/counting logic are unchanged.
No dashboard data has been regenerated. Added regression sources cover production
and explicit dev separators, historical .26 identity, no implicit expiration,
bundle derivation and old/new/malformed statistics tags. Existing historical
manifest replay keeps its mocked source counter bound to .26 rather than HEAD.
No test suite was executed.

## Phase 27E contract inventory: unchanged and fail-closed

- .github/workflows/w2mws-release.yml: input tag example, stable-tag regex,
  release_version prefix removal and application_version derivation still assume
  v3.0-dev / 3.0.0-dev. Both backend/RADE expected-pin blocks still describe the
  old dependency profile; patched-source provenance also needs explicit support.
- scripts/release/native_macos_release.py: preflight tag construction, tag(),
  validation_spec application_version, trusted validator binding and manifest
  acceptance require coordinated new-profile support. Keep canonical asset names,
  approval gates, checkpoints and candidate/automation distinction.
- scripts/release/verification.py: installer patterns are version-flexible, but
  validate_reference fixes the historical RADE revision. Preserve old-profile
  replay while binding new references to the actual new revision.
- External Native-validator-v4: normalize_spec requires historical dev tags and
  display versions, and dependency_provenance requires old backend/RADE and
  pristine sources. Keep the approved package/checksum unchanged; v5 needs an
  independently reviewed version/dependency/patch contract.
- test/release/test_w2mws_release.py, test_native_macos_release.py,
  test_native_release_delivery.py and test_verification_contract.py contain
  historical dev-identity fixtures. Add production-profile cases in Phase 27E;
  never relabel retained .26 evidence.
- test/release/fixtures/original_verification.py and native_v4_manifest.json
  remain historical. NATIVE_MACOS.md, RELEASING.md and external validator README
  examples need coordinated Phase 27E/F updates.

Current assemblers/native validation cannot deliver .27 yet. Do not bypass them,
change published tags or claim that canonical asset names imply release eligibility.

## Changed files

- CMakeLists.txt
- cmake/BuildIdentity.cmake
- src/CMakeLists.txt
- scripts/release_stats.py
- docs/RELEASE_NOTES.md (heading only)
- test/release/test_w2mws_release.py
- docs/integration/W2MWS27-production-identity.md

GO for source review and Phase 27E preparation; NO-GO for release delivery.
Compilation, runtime, packaging and regression execution remain unverified.
