# Unified W2MWS release preparation

## Production .27 contract (Phase 27E)

Production tags `v3.0.0-W2MWS.27` and application version `3.0.0-W2MWS.27`
use Native-validator-v5, schema/profile `w2mws-local-macos-release-v5`.
The approved validator content is SHA256 `c6eb223285832346dd309002868cdba78caa712c5fa8bb58c95c1a40748b2f01`.
Install the complete separate Native-validator-v5 directory; retain v4 unchanged
for historical `.26` development-tag evidence. The profile cannot be selected by
renaming an old manifest. Historical examples below remain historical instructions.

Both source and release tag must identify the exact candidate. Backend base
`43761e38920012c790c4941e39e1b0b2a2cefd59`, approved EOO patch
`37974508fdd5cff011230fb69a36160f075e2dbd5600ecf68063f9188aec037a`,
and both RADE source checkouts at `9d7a950dd6139d3a054a57a98aa19fae52471f6c`
are mandatory. Patched backend provenance is explicit; no general source exclusion
or claim of pristine backend state is permitted. Fresh mode-bound CI references
must use this production profile. Historical artifacts are never relabeled.

Use the existing commands/approval boundaries with `--release-number 27` and
`--validator-dir "$HOME/Dev/FreeDV-Release-Artifacts/Native-validator-v5"`.
Select a reviewed committed automation revision containing this profile and exact
checksum. Xcode 16.4, explicit SDK 15.5 and deployment target 11.0 remain mandatory.
The orchestrator automatically derives the production tag/version and schema.
Canonical five installer names, full payload verification, metadata-only historical
inspection, bounded GET retries, manual attestation, resume/reconciliation and
draft-only assembly are unchanged. Never dispatch against unreviewed automation.

This is source preparation, not native integration evidence. Phase 27F reconciles
documentation and executes lightweight regressions; consult its review results
for any failures. Application compilation, both-mode runtime testing, complete CI
and fresh native validation remain delivery gates. A failing fixture or skipped
check is not successful qualification.


W2MWS.26 is published as one stable product supporting RADEV1 and RADEV2.
Its frozen candidate is `53310c0c70c17495fe2f519e0525083051bb5668`. The dedicated experimental release stream is retired for future
releases. Historical tags, download classifications, validators and evidence
remain historical; do not rename them or reuse their manifests for a new build.
This document describes requirements, not authorization to run or publish them.

## Identity and fixed candidate

The single authoritative `W2MWS_RELEASE_NUMBER` is in the root `CMakeLists.txt`.
For 27, derived identities are tag `v3.0.0-W2MWS.27`, application
`3.0.0-W2MWS.27` and macOS numeric bundle build version `3.0.27`.
Historical .26 retains tag `v3.0-dev-W2MWS.26` and its development display version.
The macOS short version remains `3.0.0`; Windows numeric installer/executable
metadata retains the existing upstream-based `3.0.0.0` convention. Product,
installer, shortcuts and configuration identities stay stable across waveforms.
Linux packages and AppImages retain the existing W2MWS prefix, version/date/hash
and architecture conventions; final release names are normalized by the assembler.

After all approved source and generated documentation changes are committed,
freeze **one full candidate commit**. Successful full Windows and Linux producer
runs, the clean native Mac build checkout, its embedded source identity, and the
existing local and remote release tag must all identify that exact candidate.
There are no verification-file, documentation, workflow or statistics exclusions
from this source contract. Do not move a tag to fit a different build.

The assembler execution revision is separately recorded and can be later than
the candidate. Automated statistics updates after candidate freeze do not change
the candidate identity or make old artifacts products of the new statistics commit.

## Automation and inspection

The reviewed orchestrator is documented in
[scripts/release/NATIVE_MACOS.md](../scripts/release/NATIVE_MACOS.md). It separates
read-only `preflight` (historical metadata only with `--historical`), build/resume, human `attest`, native `validate`, approved
`stage` and approved `dispatch`. Preflight does not start checkout/configuration/
build/package stages. `--historical` permits inspecting a published target but
never marks it production eligible. It reports `mode=historical_metadata` and
`payload_verification=not_performed`, checking prerequisites, candidate/tag,
required CI jobs and installer/reference artifact metadata without payload
downloads. Production preflight and assembly retain full download/digest/format
verification. Production builds reject published targets.

Native GitHub GETs have at most three bounded attempts; writes and builds are
never automatically retried. Inspection summaries are compact; detailed logs
remain in the Mac user's `Library/Logs/FreeDV-W2MWS/native-release-preflight`
directory. Historical metadata is not a production preflight pass or a cache
substitute for verified payload bytes. See NATIVE_MACOS.md for deadlines and
recovery details.

Use Xcode 16.4 and SDK 15.5 explicitly, including SDKROOT and CMAKE_OSX_SYSROOT;
preserve compiler invocation aliases and the native Homebrew environment. The
external v4 README's older pre-publication/build example does not supersede
these SDK requirements. The historical v4 package is unchanged; .27 uses the
separate approved v5 distribution and checksum above.

The automatic Windows/Linux workflows inspect filenames in scope jobs, including
both sides of renames. `docs/RELEASE_NOTES.md` is compiled application input and
requires full application verification. Other approved release-infrastructure
names retain exact exclusions. Cheap scope jobs can start more often because
event-level path filters cannot safely inspect both rename names. Unknown/mixed
changes and incomplete comparisons remain fail-open; manual dispatch remains.

Resume verifies evidence before reuse. Orphaned delivery attempt directories/logs
are preserved and skipped rather than removed. Lost dispatch responses never
cause automatic redispatch. Historical `dispatch --reconcile` checks sealed
intent and receipts without requiring a current build/toolchain or CI artifact
eligibility, and does not restore invalidated release eligibility. If no server
run ID was retained, explicit `--confirm-run-id` follows operator review.

Use historical `.26` inspection and clearly simulated delivery testing for
rehearsals. Do not rebuild/retag `.26`, fabricate checkpoints, create dummy
production release records, or increment the counter solely for testing. A real
positive staging/dispatch rehearsal awaits a legitimate future release candidate.
Native signing, packaging and GitHub write integration are not established by
mocked regression tests.

## Verification and macOS handoff

Automatic Windows/Linux CI remains enabled for application changes. Require the
complete successful platform runs, including both RADEV1 and RADEV2 reference,
audio, loss/reporting and applicable unit, GUI, sanitizer and packaging paths.
Do not substitute one passing waveform, a partial rerun or an installer build
for the required complete verification. Numerical acceptance policies are unchanged.

Local native ARM64 universal macOS production is the default, using the reviewed
Release profile: x86_64 and arm64 slices, macOS 11.0 deployment target, Apple
Clang, ad hoc signatures, no PGO, LTO, ccache or sanitizers. The reusable
**Native-validator-v5** package contains the .27 build, invocation and
human runtime-report instructions. Use that reviewed package rather than an
archived one-release provenance tool. Its approved validator SHA256 is:

```text
c6eb223285832346dd309002868cdba78caa712c5fa8bb58c95c1a40748b2f01
```

Independently check those bytes against the approved checksum before execution.
The validator records schema `freedv-local-macos-validation`, version 5, profile
`w2mws-local-macos-release-v5`. Historical .26 retains version/profile 4 and
validator SHA256 `daefea43e55261b85041d4587e5cf6714c1674b4f307ae7b5e6b64f3b8bdae01`.
Never rename a manifest to select another profile. Retain original logs, populated dependency trees,
archives, generated build records, signatures and actual native testing evidence
for both waveforms. A universal binary or ARM64 host does not establish Intel
or Big Sur runtime success. Human testing and validator execution are distinct.

Require fresh complete native validation: candidate/tag and source cleanliness,
actual dependency/patch provenance, toolchain, each universal Mach-O slice,
minimum OS metadata, dependency closure, RPATH/symlink safety, signatures,
read-only DMG inspection, complete generated-versus-packaged inventories and
hashes. Compute and retain a trusted SHA256 of the resulting passed manifest
on the Mac, independently of its later release-asset download.

Manually dispatched hosted macOS builds remain an optional alternative through
`cmake-macos.yml` or `cmake-macos-intel-fallback.yml`, with their existing checks.
Do not claim CI provenance for local artifacts or runtime testing for hosted builds.

## Existing draft and single assembler

Use only `.github/workflows/w2mws-release.yml`. There is no new experimental
release assembler or release counter. First prepare the existing unpublished
draft for the existing candidate tag. Stage the local DMG and its passed native
manifest there without overwriting assets. Preserve the independently recorded
manifest checksum and all source evidence.

Dispatch the assembler only after approval, supplying:

* `tag`: the existing `v3.0.0-W2MWS.27` production tag (historical .26 retains its development tag).
* `candidate_commit`: the full fixed source commit, not the assembler revision.
* `windows_run_id` and `linux_run_id`: the complete successful candidate runs.
* `macos_source`: `local` by default.
* `macos_manifest_asset`: the exact staged manifest asset name.
* `macos_manifest_sha256`: the independently trusted manifest checksum.
* `macos_run_id`: only for the optional `macos_source=ci` path.

The assembler verifies CI origin, attempts, job coverage, reference artifacts,
digests, source identity, the native manifest contract and installer integrity.
It retains published-release protection, paginated draft lookup and asset
collision protection. Do not delete unrelated assets or overwrite changed assets
to force a retry. An eligible retry retains the original `PROVENANCE.json` and
adds an immutable `REVALIDATION-<run>-<attempt>.json` receipt after revalidation.
Unexpected differences require review.

The five production installer names for .27 are:

* `FreeDV-W2MWS.27-windows-x86_64.exe`
* `FreeDV-W2MWS.27-windows-arm64.exe`
* `FreeDV-W2MWS.27-linux-x86_64.AppImage`
* `FreeDV-W2MWS.27-linux-arm64.AppImage`
* `FreeDV-W2MWS.27-macos.dmg`

The draft also retains `SHA256SUMS.txt`, `PROVENANCE.json`, the native manifest
and any immutable retry evidence. Assembly leaves an unpublished draft.
Review the final payload, checksums, provenance and release notes; publication
is a separate manual action. Do not infer completed release validation from
this documentation or from the presence of these workflows.

## Documentation snapshot

Reconcile `README.md` and `USER_MANUAL.md`, preserving historical changelogs.
Generate both `USER_MANUAL.html` and `USER_MANUAL.pdf` from that same approved
Markdown snapshot using the Pandoc/LaTeX commands in the manual's developer
section and `update_freedv_manual.yml`. Inspect navigation, images and PDF layout.
Render locally without invoking that workflow's commit/push steps. Documentation
preparation against an uncommitted tree records HEAD as a source reference;
final candidate identity is frozen only after the reviewed files are committed.

## Current release notes (every W2MWS release)

Before fixing the release candidate, update `docs/RELEASE_NOTES.md` for the
root `W2MWS_RELEASE_NUMBER`. Its first line must be
`# What's New in FreeDV W2MWS.<counter>`; configuration rejects a mismatch.
Keep past release history in the user manual. Describe only supported changes;
do not add an unverified publication date or runtime-fix/performance claim.

The existing `freedv_embed_files` helper embeds this UTF-8 Markdown into the
W2MWS application. Its configure dependency causes regeneration after edits,
and the generated header is a compilation dependency. No installed document,
network service or extra Markdown renderer is required.

Before release, verify the final embedded text through Help -> Release Notes
from an offline installation. With an isolated configuration, verify first
interactive startup, X/Escape without acknowledgment, immediate persistence on
OK, same-counter restart/rebuild/reinstallation, and a newer counter. Verify
Light/Dark/System themes, keyboard navigation and HiDPI. Confirm the Setup
Wizard precedes automatic notes and normal GUI/command-line automation is not
blocked. The test-only `FREEDV_TEST_RELEASE_NOTES_STARTUP=1` opt-in is reserved
for the isolated release-notes GUI scenarios; it has no effect in release builds.

The acknowledgment is `/Application/LastAcknowledgedRelease` in the active
configuration. Manual viewing never lowers that counter. Include the finalized
notes, manual and regression changes in the candidate **before** building any
release artifacts, then follow the existing candidate identity, CI and native
macOS validator requirements unchanged within each historical/production profile.
