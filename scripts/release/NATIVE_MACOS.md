# Native macOS release build/resume tool — Phase 3

This tool stops at human runtime testing. It does not attest runtime results,
execute the native validator, create drafts, upload assets, dispatch workflows,
or publish releases. The external native v4 validator remains authoritative.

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
preflight, checkout, configure, build, package. Each attempt retains timestamps,
elapsed time, log path, outcome, errors and hashed cumulative evidence.

Atomic state updates, checkpoint history and a nonblocking OS lock protect
progress. Commands inherit the lock lease so an orphaned build prevents a second
orchestrator from starting. Do not delete the lock file to bypass a live holder.

Resume verifies all completed evidence files and the latest cumulative output
inventory, configuration, source identity, current prerequisites and CI evidence.
Completed stages are skipped. Interrupted/failed attempts and partial DMGs are
preserved, and incomplete stages get new attempts. Unexpected/stale inputs or
outputs cause a stop, not automatic deletion or rebuilding over evidence. Input
or profile changes require a new workspace. CI artifact downloads are not
repeated on resume when current metadata still binds the retained verification.

`logs/` retains complete command stdout/stderr; long commands and evidence scans
print periodic progress. Failed commands report their exit status and log path.
A sealed combined build/package log is recorded for later native validation.

Final output includes the canonical DMG, checksum JSON, `ci-references.json`,
retained preflight report, logs, populated dependency/build trees and checkpoints.
The tool performs DMG integrity/header checks and basic built-app architecture/
signature checks. Full per-binary, packaged-bundle, dependency and runtime
validation is intentionally deferred to the approved native validation process.

Mocked regression coverage does not establish a successful native build. A
reviewed Mac trial remains required before relying on this automation.
