# Unified W2MWS release preparation

## Production .28 contract (Phase 28E)

The reviewed profile is exactly `v3.0.1-W2MWS.28`, application
`3.0.1-W2MWS.28`, macOS build `3.0.28` / short version `3.0.1`, and Windows
numeric version `3.0.1.0`. Product, installer, bundle (`org.freedv.w2mws`) and
configuration identities are unchanged. No unofficial-build expiration is enabled.

Use the complete separate **Native-validator-v6** distribution. Approved script
SHA256: `055d84a691b2a205cb1ab61cc1f7f474126cc8ea9c3b980b197aa85cd737effa`.
The local manifest schema is 6 and its profile is
`w2mws-local-macos-release-v6`. Assembly/revalidation provenance uses schema 6
for .28; historical envelope/schema and acceptance rules remain unchanged.
The corrected v5 script (`8333e7ce914c094f4b56fa88d454ec21aadf6d3c9fdd0708df911341ae9f71ad`)
remains the .27 authority; unchanged v4
(`daefea43e55261b85041d4587e5cf6714c1674b4f307ae7b5e6b64f3b8bdae01`)
remains the .26 authority. Keep both historical distributions. Never relabel an
old build, manifest, reference artifact or runtime report.

The v6 backend base is `01468cc4dc58e8a07af1451ae51c0504f085f27b` with EOO patch
SHA256 `37974508fdd5cff011230fb69a36160f075e2dbd5600ecf68063f9188aec037a`.
The exact two reviewed postimages and complete selected-backend record are
verified on initial collection and final revalidation. Other pinned checkouts
remain pristine. Both RADE populations retain
`9d7a950dd6139d3a054a57a98aa19fae52471f6c`; RNNoise and archive identities are
unchanged. Do not reset an existing build cache: use a dedicated fresh .28 workspace.

Reporter test-server provenance binds
`d4f77fb0a125425d7fcd8d592ac2c4764e87f511` and the candidate's exact test recipe.
This is test-protocol provenance, not a claim that the native build populated or
ran that server. Full Linux verification additionally requires
`check-appimage-gtk (ubuntu-24.04)` and `(ubuntu-24.04-arm)`, each passing:

- System with GTK, chosen automatically.
- System with GTK, bundled GTK chosen with FREEDV_APPIMAGE_GTK.
- System without GTK, chosen automatically.

Both waveform matrices, candidate-bound mode references, artifact digests,
applicable PGO/sanitizer gates, and immutable tag/draft/asset protections remain.
Historical metadata inspection still downloads no payloads and establishes no
production eligibility. Production preflight and assembly verify payloads fully.
The candidate, tag, CI sources and native build must identify the same exact commit;
trusted automation and explicitly reviewed assembler revisions are recorded separately.

Use `--release-number 28` and
`--validator-dir "$HOME/Dev/FreeDV-Release-Artifacts/Native-validator-v6"` with
reviewed committed automation containing this exact checksum. Keep Xcode 16.4,
explicit SDKROOT/CMAKE_OSX_SYSROOT for SDK 15.5, deployment target 11.0,
universal x86_64/arm64 Release, native audio, ad hoc signing and disabled
PGO/LTO/sanitizers/ccache. Preserve the build/package log, manually perform all
12 runtime checks for both modes, then run fresh validation. Nothing here
asserts a successful build, regression run or native validation of .28.

Phase 28F owns release notes and Markdown/HTML/PDF reconciliation and authorized
lightweight regression execution. Full application CI and native validation
remain later gates. No release delivery is authorized by this source preparation.


W2MWS.26 is published as one stable product supporting RADEV1 and RADEV2.
Its frozen candidate is `53310c0c70c17495fe2f519e0525083051bb5668`. The dedicated experimental release stream is retired for future
releases. Historical tags, download classifications, validators and evidence
remain historical; do not rename them or reuse their manifests for a new build.
This document describes requirements, not authorization to run or publish them.

## Identity and fixed candidate

The single authoritative `W2MWS_RELEASE_NUMBER` is in the root `CMakeLists.txt`.
For 28, derived identities are tag `v3.0.1-W2MWS.28`, application
`3.0.1-W2MWS.28` and macOS numeric bundle build version `3.0.28`.
Historical .26 retains tag `v3.0-dev-W2MWS.26` and its development display version.
The macOS short version is `3.0.1`; Windows numeric installer/executable
metadata retains the existing upstream-based `3.0.1.0` convention. Product,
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
**Native-validator-v6** package contains the .28 build, invocation and
human runtime-report instructions. Use that reviewed package rather than an
archived one-release provenance tool. Its approved validator SHA256 is:

```text
055d84a691b2a205cb1ab61cc1f7f474126cc8ea9c3b980b197aa85cd737effa
```

Independently check those bytes against the approved checksum before execution.
The validator records schema `freedv-local-macos-validation`, version 6, profile
`w2mws-local-macos-release-v6`. Historical .27 retains v5; .26 retains version/profile 4 and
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

* `tag`: the existing `v3.0.1-W2MWS.28` production tag (historical .27/.26 retain their original tags).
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

The five production installer names for .28 are:

* `FreeDV-W2MWS.28-windows-x86_64.exe`
* `FreeDV-W2MWS.28-windows-arm64.exe`
* `FreeDV-W2MWS.28-linux-x86_64.AppImage`
* `FreeDV-W2MWS.28-linux-arm64.AppImage`
* `FreeDV-W2MWS.28-macos.dmg`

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

### Standalone shared CI preflight profile

The read-only `scripts/release/verification.py` CLI now requires `--tag` in
addition to candidate, Windows/Linux run IDs and trusted automation revision.
Use `--tag v3.0.1-W2MWS.28` for .28; use the unchanged exact historical tag for
.26/.27 inspection. Explicit selection prevents the standalone CLI from defaulting
a new release to historical GTK/reference requirements. The native orchestrator
derives and passes this profile automatically; its existing CLI is unchanged.
