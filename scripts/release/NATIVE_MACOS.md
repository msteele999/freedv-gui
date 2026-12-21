# Native macOS release orchestration — Phases 3 and 4

Build/resume stops at human runtime testing. Separate explicit commands record
human attestation, execute the unchanged external native v4 validator, stage an
unpublished draft and request assembler dispatch. It never publishes a release.
The external native v4 validator remains authoritative; mocked tests are not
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

## Commands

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
  --validator-dir "$HOME/Dev/FreeDV-Release-Artifacts/Native-validator-v4"

python3 -B scripts/release/native_macos_release.py status --workspace /absolute/workspace
python3 -B scripts/release/native_macos_release.py resume --workspace /absolute/workspace
```

The workspace must not already exist and must be outside the source checkout.
Its parent must exist. Previous checkouts, stashes, builds and artifacts are not
reset or removed. The source is cloned without hardlinks into a detached,
dedicated checkout; dependencies and packaging use existing CMake recipes.
The destructive `build_osx.sh` entry point is not used for resume.

Optional `--developer-dir`, `--sdkroot`, `--cc`, `--cxx`, `--objcxx` overrides
are explicitly recorded and must still meet v4's Xcode/SDK/compiler contract.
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
preserved, and incomplete stages get new attempts. Unexpected/stale inputs or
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

Validation requires the exact external `validate_local_macos.py` SHA256:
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
stages are verified and reused, not rebuilt.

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

Dispatch requires a ref and its explicitly reviewed full commit SHA. It checks
the ref resolves to that revision and the workflow supports the descriptive
run-name correlation introduced in Phase 4. The candidate and automation
revision remain separate identities. It displays the candidate, tag, reviewed
assembler revision, Windows/Linux IDs, asset names and manifest checksum; it
rechecks tags, draft state and downloaded staged assets immediately before
sending the existing `w2mws-release.yml` input contract with `macos_source=local`.

Intent is durably checkpointed **before** the single dispatch POST. The run is
matched by workflow, repository, reviewed head SHA, authenticated actor and
exact descriptive run title, excluding runs observed before dispatch. Its ID
and URL are recorded. A recorded dispatch is not a successful assembly claim;
inspect the run and resulting draft separately. The assembler never publishes.

If a response is lost or no unique run appears in bounded read-only lookups:

```bash
python3 -B scripts/release/native_macos_release.py dispatch \
  --workspace /absolute/workspace --reconcile
```

Reconciliation only queries existing runs; it never sends another dispatch.
A prior intent blocks another POST even if the original request may not have
reached GitHub. Zero or multiple matches require manual investigation; there
is deliberately no automatic intent-reset or redispatch override. Avoid
concurrent external dispatches for the same release. GitHub provides no atomic
transaction spanning tag/ref/draft checks and writes; preserve these identities
during the operation. Checks immediately before and after detect observed races,
and no existing bytes are overwritten.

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
The upgrade is recorded, retains the exact validator pin, and invalidates native
validation and later delivery evidence without rebuilding. Later commands use
the recorded active automation revision. The assembler ref is reviewed separately
at dispatch. Uncommitted code cannot pass the trusted-source checks; Phase 5
will perform the supervised native rehearsal after review and commit.
