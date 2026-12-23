# Native macOS release orchestration

## Production .27 contract (Phase 27E)

Production tags `v3.0.0-W2MWS.27` and application version `3.0.0-W2MWS.27`
use Native-validator-v5, schema/profile `w2mws-local-macos-release-v5`.
The approved validator content is SHA256 `8333e7ce914c094f4b56fa88d454ec21aadf6d3c9fdd0708df911341ae9f71ad`.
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
and fresh native validation remain delivery gates.


Build/resume stops at human runtime testing. Separate explicit commands record
human attestation, execute the selected approved external native validator, stage an
unpublished draft and request assembler dispatch. It never publishes a release.
The external v5 validator is authoritative for .27; unchanged v4 remains
authoritative for historical .26. Mocked tests are not
native validation or runtime testing.

## Prerequisites

Use native ARM64 Python, installed Xcode 16.4/SDK 15.5/Apple Clang 17, the
existing Autotools/Gettext/CMake/pkg-config tools and authenticated GitHub CLI.
No prerequisites are automatically installed or upgraded.

Provide an existing ARM64-capable `dylibbundler` executable and a prepared Python
venv with working `python3`, `pip3`, `dmgbuild`, and all dependencies. Keep this
venv unchanged during the run. The existing packaging recipe's expected
`build_osx/src/dmg-venv` is linked to this prepared environment. Its pip call is
restricted to offline satisfaction of already installed packages: configuration,
indexes, find-links, caches and upgrades are disabled; package inventories are
checked before and after packaging. Missing/broken requirements fail preflight.
Do not move a venv prepared at another path; its entry points may be invalid.

The local source repository must already contain the full candidate and local
release tag. The GitHub tag and successful complete Windows/Linux runs must
identify that same candidate. Source/helper/validator/package paths are inputs,
not instructions to install anything.

The automation revision must contain the exact reviewed orchestrator and shared
verification module being executed. An uncommitted implementation cannot pass
this provenance check. No branch switching, tag creation or source updates are
performed by the tool.

## Read-only prerequisite and identity preflight

W2MWS.26 is published at candidate
`53310c0c70c17495fe2f519e0525083051bb5668`. Never move its tag, create a
replacement draft, or combine its artifacts with CI from a newer automation
commit. The application candidate and automation revision are separate inputs.

`preflight` accepts the same explicit inputs as `prepare`. It observes native
prerequisites and verifies the candidate counter, canonical source origin,
existing local/remote tag and complete required CI job/step matrices. With
`--historical`, it checks installer/reference inventories and fresh artifact
metadata only: repository/run/source identity, declared digest, size and expiry.
It does not download installer or reference payloads. Without `--historical`,
full production preflight still downloads and verifies all eight payloads,
including size, SHA256, archive/installer format and final freshness checks. It does
not create the prospective workspace or any production checkpoint, clone a
checkout, configure dependencies, compile, package, validate a native build or
write to GitHub. Production artifact downloads use disposable scratch storage. Detailed command
and API-response logs are retained under
`~/Library/Logs/FreeDV-W2MWS/native-release-preflight/inspection-*/inspection.log`,
in unique private directories. The console prints that durable location and a
compact final summary; failures do not dump raw API responses. Logs are not
automatically deleted or used as a historical evidence cache.

```bash
python3 -B scripts/release/native_macos_release.py preflight \
  --historical --release-number 26 \
  --candidate 53310c0c70c17495fe2f519e0525083051bb5668 \
  --windows-run-id 50558188865 --linux-run-id 50558188833 \
  --automation-revision FULL_REVIEWED_AUTOMATION_COMMIT \
  --source "$HOME/Dev/FreeDV-W2MWS" \
  --workspace "$HOME/Dev/FreeDV-Release-Artifacts/inspection-only" \
  --packaging-env "$HOME/Dev/release-packaging-venv" \
  --dylibbundler "$HOME/Dev/FreeDV-W2MWS/macdylibbundler/dylibbundler" \
  --validator-dir "$HOME/Dev/FreeDV-Release-Artifacts/Native-validator-v4"
```

Run the reviewed script from a separate automation checkout. Keep the preserved
`.26` source/build checkout at its original candidate; do not switch it to a new
automation commit merely to obtain this script. `--source` points to that preserved
checkout while the script's own Git revision supplies the trusted automation.

Historical mode inspects original source/CI evidence and current prerequisites;
it does not establish historical build causality or assert fresh native testing.
It explicitly reports `mode=historical_metadata`,
`payload_verification=not_performed` and `production_eligible=false`, even if
inspection passes. Metadata indicates API-reported availability; it does not
prove that payload bytes can be downloaded, have a matching hash, or are valid
installers. Historical records never substitute for production verification.
It does not require 20 GB of production-build free space; local diagnostics still
need space. No historical evidence caching or payload reuse is introduced. Published targets are rejected in production
preflight and before `prepare` can reach checkout/build stages. Omit
`--historical` to check future production-build eligibility; this is still not a
native-validation or release-delivery approval. There is no historical build or
published-release bypass for `prepare`, `stage` or a new dispatch.

## Build commands

Example for a future reviewed release; substitute actual values and paths:

```bash
python3 -B scripts/release/native_macos_release.py prepare \
  --release-number 27 --candidate FULL_CANDIDATE_COMMIT \
  --windows-run-id WINDOWS_RUN --linux-run-id LINUX_RUN \
  --automation-revision FULL_REVIEWED_AUTOMATION_COMMIT \
  --source "$HOME/Dev/FreeDV-W2MWS" \
  --workspace "$HOME/Dev/FreeDV-Release-Artifacts/W2MWS.27-build" \
  --packaging-env "$HOME/Dev/release-packaging-venv" \
  --dylibbundler "$HOME/Dev/FreeDV-W2MWS/macdylibbundler/dylibbundler" \
  --validator-dir "$HOME/Dev/FreeDV-Release-Artifacts/Native-validator-v5"

python3 -B scripts/release/native_macos_release.py status --workspace /absolute/workspace
python3 -B scripts/release/native_macos_release.py resume --workspace /absolute/workspace
```

The workspace must not already exist and must be outside the source checkout.
Its parent must exist. Previous checkouts, stashes, builds and artifacts are not
reset or removed. The source is cloned without hardlinks into a detached,
dedicated checkout; dependencies and packaging use existing CMake recipes.
The destructive `build_osx.sh` entry point is not used for resume.

Optional `--developer-dir`, `--sdkroot`, `--cc`, `--cxx`, `--objcxx` overrides
are explicitly recorded and must still meet the selected validator's Xcode/SDK/compiler contract.
Compiler invocation paths retain `clang++`/`c++` aliases; resolved executable paths
and SHA256 values are recorded separately. Resolving an alias before invoking it
can change the compiler's driver mode. Dependency compilation remains delegated
to the pinned recipes, whose populated build records the validator checks.
`--jobs` controls parallel compilation; `--min-free-gb` defaults to 20.
No arbitrary CMake/compiler flags are accepted. SDKROOT, CMAKE_OSX_SYSROOT,
universal architectures and macOS 11.0 are explicit; PGO/LTO/sanitizers/ccache
are disabled. The caller's native Homebrew PATH is preserved.

## Checkpoints and recovery

`state.json` contains immutable inputs and their digest, trusted automation
identities, toolchain observations and per-stage attempt records. Stages are
preflight, checkout, configure, build, package, attest, validate, stage and
dispatch. Each attempt retains timestamps,
elapsed time, log path, outcome, errors and hashed cumulative evidence.

Atomic state updates, checkpoint history and a nonblocking OS lock protect
progress. Commands inherit the lock lease so an orphaned build prevents a second
orchestrator from starting. Do not delete the lock file to bypass a live holder.

Resume verifies all completed evidence files and the latest cumulative output
inventory, configuration, source identity, current prerequisites and CI evidence.
Completed stages are skipped. Interrupted/failed attempts and partial DMGs are
preserved, and incomplete stages get new attempts. Delivery attempt allocation
skips any directory or log left behind before its checkpoint was durable,
records the orphan path and leaves its bytes in place. It never deletes orphaned
evidence to reuse a number; an unsafe symlink stops recovery. Unexpected/stale inputs or
outputs cause a stop, not automatic deletion or rebuilding over evidence. Input
or build profile changes require a new workspace. CI artifact downloads are not
repeated on resume when current metadata still binds the retained verification.

`logs/` retains complete command stdout/stderr; long commands and evidence scans
print periodic progress. Failed commands report their exit status and log path.
A sealed combined build/package log is recorded for later native validation.

Final output includes the canonical DMG, checksum JSON, `ci-references.json`,
retained preflight report, logs, populated dependency/build trees and checkpoints.
The tool performs DMG integrity/header checks and basic built-app architecture/
signature checks. Full per-binary, packaged-bundle, dependency and runtime
validation occurs only through the explicit `validate` command below.

Mocked regression coverage does not establish a successful native build. A
reviewed Mac trial remains required before relying on this automation.


## Runtime attestation and native validation

After mounting and actually testing the exact canonical DMG on ARM64, run:

```bash
python3 -B scripts/release/native_macos_release.py attest \
  --workspace /absolute/workspace --operator "Mark W2MWS" \
  --report-reference "Manual test record/path or issue URL" --architecture arm64
python3 -B scripts/release/native_macos_release.py validate --workspace /absolute/workspace
```

`attest` presents these twelve existing checks and requires an exact interactive
confirmation phrase containing the tag and full DMG hash:

1. Normal application launch.
2. Correct About version.
3. Startup release notes display.
4. Release notes acknowledgment persistence.
5. Help menu release notes.
6. Light and dark themes.
7. Audio device enumeration.
8. RADEV1 start and stop.
9. RADEV2 start and stop.
10. Stopped modem waveform switching.
11. Waveform selection persistence.
12. Normal application shutdown.

The validator-compatible runtime report records the operator/reference, actual
UTC confirmation time, candidate, application version, ARM64 architecture and
DMG hash. It states that testing was reported by a human. Build or packaging
success never implies runtime success. A changed DMG invalidates attestation
and every dependent stage, and also fails the retained packaging checkpoint.
Preserve and investigate that workspace rather than replacing its artifacts.

Validation for production .27 requires the exact external v5 `validate_local_macos.py` SHA256:
`8333e7ce914c094f4b56fa88d454ec21aadf6d3c9fdd0708df911341ae9f71ad`. Historical .26 uses unchanged v4; its checksum is
`daefea43e55261b85041d4587e5cf6714c1674b4f307ae7b5e6b64f3b8bdae01`.
The tool supplies release, checkout, build, sealed log, DMG, runtime report,
verified CI references and Xcode arguments. Each attempt gets a new output
directory; failed manifests and complete command logs remain available. The
sealed build/package log is never appended to by delivery commands. Optional
`--opus-archive /path/opus-1.6.1.tar.gz` and
`--wxwidgets-archive /path/wxWidgets-3.4.0.tar.bz2` select retained archives
when the validator cannot discover them. The validator verifies their contents.

A zero exit code alone is insufficient: the returned v4 manifest must report
success and match the exact runtime, source, release, CI references, validator
and DMG evidence. Its bytes and SHA256 are checkpointed. A content-addressed
copy is used as the draft asset, preserving the validator's original output.
Retry `validate` after resolving a validation failure; completed build/package
stages are verified and reused, not rebuilt. After a staging/upload failure,
retry `stage` rather than unnecessarily regenerating a passed manifest: a fresh
validation changes its timestamp and checksum, and immutable assembly provenance
correctly rejects different manifest inputs. Keep every prior attempt.

## Draft staging and supervised dispatch

```bash
python3 -B scripts/release/native_macos_release.py stage --workspace /absolute/workspace
python3 -B scripts/release/native_macos_release.py dispatch \
  --workspace /absolute/workspace --assembler-ref w2mws \
  --assembler-revision FULL_REVIEWED_ASSEMBLER_COMMIT
```

Both commands display the intended operation and require an exact interactive
`APPROVE STAGE <tag>` or `APPROVE DISPATCH <tag>` phrase. There is no automatic
approval flag. Authenticated GitHub CLI access needs release-write permission
for staging and workflow-dispatch permission for dispatch; protect the local
workspace and credentials. Logs retain provenance and operator references.

Staging checks the existing local and remote tag against the candidate. It
never creates or changes tags. Published releases are rejected. Draft lookup
is paginated. A missing draft is created using `docs/RELEASE_NOTES.md` from the
candidate, with `--verify-tag --draft`; existing draft notes and unrelated
assets are preserved. Only the canonical DMG and passed manifest are uploaded.
Existing assets are downloaded and compared by size and SHA256 before reuse;
differing or incomplete assets stop the operation. No `--clobber`, asset delete
or release-publish operation exists. Repeating `stage` after a lost upload
response safely discovers and reuses identical uploaded bytes.

Dispatch requires an actual unambiguous branch or tag name and its explicitly
reviewed full commit SHA. A bare commit SHA is not a substitute for the ref;
branch/tag name ambiguity is rejected before the POST. Annotated tags are peeled
read-only and their original object identity is retained. It checks
the ref resolves to that revision and the workflow supports the descriptive
run-name correlation introduced in Phase 4. The candidate and automation
revision remain separate identities. It displays the candidate, tag, reviewed
assembler revision, Windows/Linux IDs, asset names and manifest checksum; it
rechecks tags, draft state and downloaded staged assets immediately before
sending the existing `w2mws-release.yml` input contract with `macos_source=local`.

Intent and approval are sealed in a hashed file and durably checkpointed
**before** the single dispatch POST. The POST explicitly selects GitHub API
version `2026-03-10`, whose documented response includes `workflow_run_id`,
`run_url` and `html_url`. The returned run is fetched from the canonical repository
and checked against the approved actor, workflow, ref, revision and descriptive
run title. The response and run receipt are retained and hashed. A recorded run
is not an assembly-success claim. Inspect its outcome and the draft separately;
there is no publication command.

[GitHub dispatch response contract](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event).
This contract was inspected during implementation, and a read-only GET confirmed
selection of API version `2026-03-10`. No live dispatch was made.

If the response is lost, empty/legacy, malformed or the returned run cannot yet
be verified, the intent prevents another POST. Start with read-only historical
reconciliation:

```bash
python3 -B scripts/release/native_macos_release.py dispatch \
  --workspace /absolute/workspace --reconcile
```

A sealed returned run ID can be verified directly. Without one, the tool lists
candidate run IDs but does not infer causality from a matching title. Inspect
GitHub and the retained intent/logs, then explicitly confirm the correct run:

```bash
python3 -B scripts/release/native_macos_release.py dispatch \
  --workspace /absolute/workspace --reconcile --confirm-run-id ACTUAL_REVIEWED_ID
```

This performs GET requests only, checks the run against the sealed intent and
appends a hashed historical receipt. It does not require current toolchain,
validator, build/DMG files, draft state or unexpired CI artifacts. It preserves
the original attempt status and never restores invalidated delivery eligibility.
Changed intent/receipt bytes are rejected. Old unsealed intents require manual
historical review; the tool will not manufacture a seal or redispatch them.

There is no automatic intent-reset or redispatch override. If the request never
reached GitHub, manual review is required. Maintain one operator/workspace for a
release operation, and freeze the reviewed ref/tag/draft during writes. GitHub
has no atomic transaction spanning client-side checks and writes; returned run
identity is checked, and observed inconsistencies fail closed. Concurrent human
publication remains an operational hazard, not a guarantee solved by local locks.

## Delivery evidence, resume and automation upgrades

`delivery/` holds runtime reports, separate validation attempts, manifest copies,
asset verification downloads, staging receipts and dispatch intent/receipts.
These do not alter the original cumulative Phase 3 evidence. Existing state
schema version 1 is extended with delivery attempts, optional `release_ci`,
`active_automation` and `automation_history`; immutable build inputs stay intact.
Downloads are retained for auditing; allow disk space for multiple DMG copies.

`status` and `resume` rehash retained evidence and invalidate dependent delivery
stages on changed DMG, runtime, validator or manifest evidence. `resume` performs
only incomplete build stages and then prints the next explicit command; it
never silently attests, validates, stages or dispatches. Local status does not
query draft assets; stage/dispatch explicitly verify their current remote bytes.
A pending dispatch intent always requires reconciliation or manual review.

To refresh expired/replaced CI references for the same exact candidate:

```bash
python3 -B scripts/release/native_macos_release.py resume --workspace /absolute/workspace \
  --windows-run-id NEW_WINDOWS_RUN --linux-run-id NEW_LINUX_RUN
```

Both IDs are required and shared preflight fully verifies the replacement
references. They are stored separately from the original build snapshot.
Runtime attestation and the native build remain valid; validation, staging and
dispatch evidence are invalidated. The same pair can be supplied to `validate`.

A completed Phase 3 workspace can explicitly accept reviewed newer orchestration
without rewriting its original build identity:

```bash
python3 -B scripts/release/native_macos_release.py resume --workspace /absolute/workspace \
  --automation-revision FULL_REVIEWED_PHASE4_AUTOMATION_COMMIT
```

The current orchestrator/shared module must match that trusted Git revision;
the original recorded source hashes are checked against historical Git objects.
Resolved compiler-path metadata can be added separately for valid older
checkpoints without rewriting their build evidence. Invocation paths, compiler
bytes and all previously recorded prerequisites must still match exactly.
The upgrade is recorded, requires the validator pin of the explicitly reviewed
active automation (preserving the original pin in immutable build inputs), and invalidates native
validation and later delivery evidence without rebuilding. Later commands use
the recorded active automation revision. The assembler ref is reviewed separately
at dispatch. Uncommitted code cannot pass the trusted-source checks; Phase 5
will perform the supervised native rehearsal after review and commit.


## Safe Phase 5C rehearsal and remaining limitations

The existing `.26` build is manual, not an orchestrator-created workspace.
There is no import command. Do not fabricate completed checkpoints, normalize its
cache or rebuild it to satisfy fresh-workspace expectations. In particular,
v4 accepts its empty architecture cache using effective universal flags, while
new orchestration supplies an explicit cache value. Both are legitimate.

The external v4 package and approved checksum remain unchanged. Its older README
contains pre-publication wording and a build example without explicit SDK setup.
For new builds, this repository's explicit SDKROOT/CMAKE_OSX_SYSROOT profile is
authoritative guidance; the unchanged validator still requires historical SDK
evidence. Its sample must not be used to justify an implicit-SDK rebuild.

After review and commit, a supervised rehearsal should:

1. Run historical preflight with `.26`'s exact candidate and original CI IDs.
   Artifact expiration still fails closed. Do not substitute newer-candidate CI.
2. Optionally run the unchanged standalone validator on the preserved original
   `.26` checkout/build/log/DMG, using a new local validation output directory.
   Actual runtime claims must come from genuine operator testing of that DMG.
3. Run the lightweight delivery tests with fake GitHub/validator subprocesses in
   disposable fixture workspaces. The wrapped `native_v4_manifest.json` fixture
   is explicitly synthetic, not a validation manifest or production provenance.
   Tests exercise the actual assembler's v4 schema checker, but not codesign,
   hdiutil, real CMake compilation or a live dispatch.
4. Exercise lost responses, duplicate-looking runs, partial uploads, incomplete
   server-side assets, orphan attempts and historical reconciliation in that
   simulation. Incomplete server uploads stop for manual review; nothing is
   automatically overwritten/deleted.
5. Defer positive live staging and dispatch to the next legitimately approved
   release candidate. Do not create dummy production tags/drafts or increment
   the release counter solely for a rehearsal.

A fully live positive end-to-end production delivery cannot be rehearsed against
the already published `.26` release. Historical validation plus simulated
orchestration is partial integration evidence, not proof of a fresh automated
native build. Native compiler/linker, packaging and GitHub write integration
still require supervised execution at the next appropriate release boundary.


## Native GitHub GET reliability

The native orchestrator's GitHub GET transport uses at most three total attempts,
with backoff of 2 and 5 seconds. Metadata requests have a 45-second per-attempt
limit and 150-second overall budget; downloads have 120-second per-attempt limits
and a 370-second overall budget. Process termination has bounded cleanup waits.
Interrupted downloads restart from empty temporary output; all subsequent size,
digest, format and provenance checks remain mandatory.

Only recognized transient connection interruptions/timeouts, temporary name
resolution failures and HTTP 408/429/500/502/503/504 are retried. Authentication,
permission, not-found and other deterministic failures stop. Validation failures
never cause retry. Builds, release mutations/uploads and dispatch POSTs are never
automatically retried. This does not change the assembler's verification policy
or its independent transport, or the standalone shared verifier's transport.

Console messages identify operation, attempt count, bounded backoff and failure
category. Complete stdout/stderr and attempt diagnostics stay in the retained
local log, not the console. Protect those logs when sharing them. A failed
inspection remains failed; re-run only the appropriate inspection after resolving
its reported cause. Historical metadata inspection does not need another full
installer download attempt.
