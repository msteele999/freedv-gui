"""Checkpointed native release preparation, human attestation and draft assembly.

GitHub writes require interactive approval. Runtime results are human reports;
validation uses the exact approved external v4 script. Never publishes releases.
"""
import argparse
import base64
import ast
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import selectors
import shlex
import shutil
import signal
import subprocess
import sys
import textwrap
import tempfile
import time
import uuid
from urllib.parse import quote

import verification as contract

VALIDATOR_SHA256 = "daefea43e55261b85041d4587e5cf6714c1674b4f307ae7b5e6b64f3b8bdae01"
VALIDATOR_V5_SHA256 = "8333e7ce914c094f4b56fa88d454ec21aadf6d3c9fdd0708df911341ae9f71ad"

VALIDATOR_V6_SHA256 = "055d84a691b2a205cb1ab61cc1f7f474126cc8ea9c3b980b197aa85cd737effa"

def validator_contract(number):
    if type(number) is not int or number not in (26, 27, 28):
        raise RuntimeError("Unsupported unified release number")
    return {26: (4, VALIDATOR_SHA256), 27: (5, VALIDATOR_V5_SHA256), 28: (6, VALIDATOR_V6_SHA256)}[number]

DISPATCH_API_VERSION = "2026-03-10"
DELIVERY_STAGES = ("attest", "validate", "stage", "dispatch")
CHECKLIST = (
    "Normal application launch", "Correct About version", "Startup release notes display",
    "Release notes acknowledgment persistence", "Help menu release notes", "Light and dark themes",
    "Audio device enumeration", "RADEV1 start and stop", "RADEV2 start and stop",
    "Stopped modem waveform switching", "Waveform selection persistence", "Normal application shutdown",
)
ASSEMBLER_RUN_NAME = "run-name: 'Assemble ${{ inputs.tag }} | candidate ${{ inputs.candidate_commit }} | macOS ${{ inputs.macos_manifest_sha256 || inputs.macos_run_id }}'"


SCRIPT = "scripts/release/native_macos_release.py"
STAGES = ("preflight", "checkout", "configure", "build", "package")
PROFILE = {
    "CMAKE_BUILD_TYPE": "Release", "CMAKE_OSX_DEPLOYMENT_TARGET": "11.0",
    "CMAKE_OSX_ARCHITECTURES": "x86_64;arm64", "BUILD_OSX_UNIVERSAL": "ON",
    "USE_NATIVE_AUDIO": "ON", "W2MWS_PACKAGE": "ON", "UNITTEST": "OFF",
    "BOOTSTRAP_WXWIDGETS": "ON", "USE_STATIC_SPEEXDSP": "ON", "USE_STATIC_PORTAUDIO": "ON",
    "USE_STATIC_SAMPLERATE": "ON", "USE_STATIC_SNDFILE": "ON", "USE_STATIC_LIBRESSL": "ON",
    "ENABLE_LTO": "OFF", "PGO_INSTRUMENT": "OFF", "PGO_USE_PROFILE": "",
    "ENABLE_ASAN": "OFF", "ENABLE_TSAN": "OFF", "ENABLE_UBSAN": "OFF", "ENABLE_RTSAN": "OFF",
    "ENABLE_AUDIO_DIAG_LOGGING": "OFF", "MACOS_CODESIGN_IDENTITY": "-",
    "MACOS_CODESIGN_KEYCHAIN_PROFILE": "", "CMAKE_C_COMPILER_LAUNCHER": "",
    "CMAKE_CXX_COMPILER_LAUNCHER": "", "CMAKE_OBJCXX_COMPILER_LAUNCHER": "",
}


def require(value, message):
    if not value: raise RuntimeError(message)


def utc():
    return datetime.now(timezone.utc).isoformat()


def invocation_path(value):
    # Resolving clang++ to clang changes driver mode. Resolve only for evidence.
    return Path(os.path.abspath(Path(value).expanduser()))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def atomic_json(path, value):
    temporary = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    with temporary.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)
    descriptor = os.open(path.parent, os.O_RDONLY)
    try: os.fsync(descriptor)
    finally: os.close(descriptor)


@contextmanager
def locked(workspace):
    import fcntl
    require(not (workspace / ".lock").is_symlink(), "Workspace lock must not be a symlink")
    descriptor = os.open(workspace / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        try: fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Workspace is busy; another orchestrator or child command still holds the lock")
        os.ftruncate(descriptor, 0)
        os.write(descriptor, f"pid={os.getpid()} started={utc()}\n".encode())
        yield descriptor
    finally:
        # Children inherit this open description: never unlock an orphan's lease.
        os.close(descriptor)


class GitHubReadFailure(RuntimeError):
    def __init__(self, summary, transient):
        super().__init__(summary)
        self.transient = transient


def github_failure(stderr):
    http = re.search(r"HTTP(?:/[^ ]+)?[ :]+(\d{3})", stderr, re.IGNORECASE)
    if http:
        status = int(http[1])
        return GitHubReadFailure(f"HTTP {status}", status in (408, 429, 500, 502, 503, 504))
    for pattern, label in ((r"connection reset|connection aborted|unexpected EOF|TLS handshake timeout", "connection interrupted"),
                           (r"i/o timeout|context deadline exceeded|timed out|timeout awaiting|client\.timeout exceeded", "network timeout"),
                           (r"temporary failure in name resolution|temporary network failure", "temporary network failure")):
        if re.search(pattern, stderr, re.IGNORECASE): return GitHubReadFailure(label, True)
    return GitHubReadFailure("request failed; inspect retained diagnostics", False)


def is_github_get(args):
    if args[:2] != ["gh", "api"]: return False
    for i, arg in enumerate(args):
        if arg in ("--input", "-f", "-F", "--field", "--raw-field") or arg.startswith(("--input=", "--field=", "--raw-field=", "-f", "-F")): return False
        if arg in ("--method", "-X") and (i + 1 == len(args) or args[i + 1].upper() != "GET"): return False
        if arg.startswith("--method=") and arg != "--method=GET": return False
        if arg.startswith("-X") and arg not in ("-X", "-XGET"): return False
    return True


class Runner:
    """Drain both streams, retain complete logs, and print periodic progress."""
    def __init__(self, log, env, lock_fd=None):
        self.log, self.env, self.lock_fd = log, env, lock_fd

    def run(self, args, *, cwd=None, capture=False, output=None):
        args = [str(arg) for arg in args]
        if not is_github_get(args): return self._run_once(args, cwd=cwd, capture=capture, output=output)
        per_attempt, total = (120, 370) if output is not None else (45, 150)
        deadline = time.monotonic() + total
        for attempt in range(1, 4):
            remaining = deadline - time.monotonic()
            if remaining <= 0: raise RuntimeError(f"GitHub GET deadline exceeded; log: {self.log}")
            if output is not None:
                output.seek(0); output.truncate(0); output.flush()
            with self.log.open("ab") as log:
                log.write(f"\nGET attempt {attempt}/3; timeout={min(per_attempt, remaining):.1f}s\n".encode())
            print(f"  GitHub GET attempt {attempt}/3: {args[-1]}", flush=True)
            try:
                return self._run_once(args, cwd=cwd, capture=capture, output=output, timeout=min(per_attempt, remaining))
            except GitHubReadFailure as error:
                with self.log.open("ab") as log: log.write(f"GET attempt {attempt} failed: {error}; transient={error.transient}\n".encode())
                if not error.transient or attempt == 3:
                    raise RuntimeError(f"GitHub GET failed after {attempt} attempt(s): {error}. Check connectivity/access and retry inspection. Log: {self.log}") from error
                delay = (2, 5)[attempt - 1]
                if time.monotonic() + delay >= deadline: raise RuntimeError(f"GitHub GET deadline exceeded after {attempt} attempt(s). Log: {self.log}") from error
                print(f"  Transient GET failure: {error}; retrying in {delay}s", flush=True)
                time.sleep(delay)
            except OSError as error:
                raise RuntimeError(f"GitHub GET failed after {attempt} attempt(s): local request I/O failed ({type(error).__name__}). Inspect tooling/storage. Log: {self.log}") from error

    def _run_once(self, args, *, cwd=None, capture=False, output=None, timeout=None):
        args = [str(arg) for arg in args]
        print("  " + shlex.join(args), flush=True)
        started = time.monotonic()
        captured = bytearray()
        stderr_tail = bytearray()
        with self.log.open("ab") as log:
            log.write(("\n[" + utc() + "] " + shlex.join(args) + "\n").encode())
            proc = subprocess.Popen(args, cwd=cwd, env=self.env, stdout=output or subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True,
                                    pass_fds=() if self.lock_fd is None else (self.lock_fd,))
            selector = selectors.DefaultSelector()
            if output is None: selector.register(proc.stdout, selectors.EVENT_READ, "stdout")
            selector.register(proc.stderr, selectors.EVENT_READ, "stderr")
            heartbeat, exited = started, None
            try:
                while selector.get_map() or proc.poll() is None:
                    if timeout is not None and time.monotonic() - started >= timeout:
                        raise GitHubReadFailure("network operation deadline exceeded", True)
                    for key, _ in selector.select(timeout=1):
                        data = os.read(key.fileobj.fileno(), 65536)
                        if not data:
                            selector.unregister(key.fileobj)
                            key.fileobj.close()
                            continue
                        log.write(data)
                        log.flush()
                        if capture and key.data == "stdout": captured.extend(data)
                        if key.data == "stderr":
                            stderr_tail.extend(data); del stderr_tail[:-32768]
                    now = time.monotonic()
                    if now - heartbeat >= 10:
                        print(f"  Still running ({now - started:.0f}s); log: {self.log}", flush=True)
                        heartbeat = now
                    if proc.poll() is not None:
                        exited = exited or now
                        require(now - exited < 5, "Command exited with undrained child output; inspect the log")
                code = proc.wait()
                log.write(f"\n[exit={code}, elapsed={time.monotonic() - started:.2f}s]\n".encode())
                if code != 0 and timeout is not None: raise github_failure(stderr_tail.decode("utf-8", errors="replace"))
                require(code == 0, f"Command failed (exit {code}): {shlex.join(args)}. See {self.log}")
            except BaseException:
                try: os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError: pass
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait(timeout=5)
                raise
            finally:
                selector.close()
                for stream in (proc.stdout, proc.stderr):
                    if stream and not stream.closed: stream.close()
        return captured.decode("utf-8") if capture else ""


def file_evidence(path):
    if path.is_symlink(): return {"type": "symlink", "target": os.readlink(path)}
    require(path.is_file(), f"Required evidence is missing: {path}")
    return {"type": "file", "sha256": contract.sha256(path), "size": path.stat().st_size,
            "mode": path.stat().st_mode & 0o7777}


def inventory(root, predicate=lambda _: True):
    require(root.is_dir() and not root.is_symlink(), f"Missing/unsafe evidence tree: {root}")
    result = {".": {"type": "directory", "mode": root.stat().st_mode & 0o7777}}
    heartbeat = time.monotonic()
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in list(dirs):
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            if name == ".git": dirs.remove(name)
            elif path.is_symlink():
                result[relative] = file_evidence(path)
                dirs.remove(name)
            elif predicate(path): result[relative] = {"type": "directory", "mode": path.stat().st_mode & 0o7777}
        for name in files:
            path = Path(directory) / name
            if predicate(path): result[path.relative_to(root).as_posix()] = file_evidence(path)
        if time.monotonic() - heartbeat > 10:
            print(f"  Checking retained evidence: {root}", flush=True)
            heartbeat = time.monotonic()
    return result


def cache_values(path):
    return {m[1]: m[2] for line in path.read_text().splitlines()
            if (m := re.match(r"([^/#][^:=]*):[^=]+=(.*)", line))}


def compatible_toolchain(recorded, observed):
    # Older checkpoints already bind invocation, compiler bytes and every prerequisite.
    # Additional resolved-path metadata alone does not require recompilation.
    additions = set(observed) - set(recorded)
    return additions <= {name + "_resolved" for name in ("C", "CXX", "OBJCXX")} and all(
        key in observed and observed[key] == value for key, value in recorded.items())


def verify_configuration(build, toolchain):
    cache = cache_values(build / "CMakeCache.txt")
    for key, expected in PROFILE.items():
        actual = cache.get(key)
        if expected in ("ON", "OFF"):
            actual = "ON" if str(actual).upper() in ("ON", "TRUE", "1", "YES") else "OFF" if str(actual).upper() in ("OFF", "FALSE", "0", "NO") else actual
        require(actual == expected, f"Configuration mismatch: {key}={actual!r}; expected {expected!r}. Use a fresh workspace for profile changes")
    require(Path(cache.get("CMAKE_OSX_SYSROOT", "")).resolve() == Path(toolchain["sdkroot"]), "Missing or wrong explicit CMAKE_OSX_SYSROOT")
    require(cache.get("CMAKE_GENERATOR") == "Unix Makefiles", "Expected Unix Makefiles")
    version = ".".join(cache.get(f"CMAKE_CACHE_{part}_VERSION", "") for part in ("MAJOR", "MINOR", "PATCH"))
    for language in ("C", "CXX", "OBJCXX"):
        require(invocation_path(cache.get(f"CMAKE_{language}_COMPILER", "")) == Path(toolchain[language]), f"Unexpected {language} compiler")
        record = (build / "CMakeFiles" / version / f"CMake{language}Compiler.cmake").read_text()
        require(f'set(CMAKE_{language}_COMPILER_ID "AppleClang")' in record and
                re.search(rf'set\(CMAKE_{language}_COMPILER_VERSION "17\.', record),
                f"Expected recorded Apple Clang 17 for {language}")
    text = (build / "src/CMakeFiles/FreeDV.dir/flags.make").read_text().replace("\\\n", " ")
    for name in ("C_FLAGS", "CXX_FLAGS"):
        matches = re.findall(rf"(?m)^{name} = (.*)$", text)
        require(len(matches) == 1, f"Missing/ambiguous {name}")
        args = shlex.split(matches[0])
        arches = [args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "-arch"]
        roots = [args[i + 1] for i, arg in enumerate(args[:-1]) if arg == "-isysroot"]
        require(set(arches) == {"x86_64", "arm64"}, f"Missing universal flags in {name}")
        require(roots and all(Path(value).resolve() == Path(toolchain["sdkroot"]) for value in roots), f"Missing explicit SDK flags in {name}")
        require("-mmacosx-version-min=11.0" in args, f"Missing macOS 11.0 target in {name}")


class Release:
    def __init__(self, workspace, state, runner_factory=Runner):
        self.root, self.state, self.runner_factory = workspace, state, runner_factory
        self.checkout = workspace / "checkout"
        self.build = self.checkout / "build_osx"
        self.runner = None

    def save(self):
        self.state["sequence"] += 1
        self.state["updated_at"] = utc()
        atomic_json(self.root / "state.json", self.state)
        history = self.root / "checkpoints" / f"{self.state['sequence']:06d}.json"
        require(not history.exists(), f"Checkpoint collision: {history}")
        atomic_json(history, self.state)

    def environment(self, sdk=None):
        env = {key: value for key, value in os.environ.items() if not key.startswith("PIP_")}
        for key in ("CFLAGS", "CXXFLAGS", "OBJCXXFLAGS", "CPPFLAGS", "LDFLAGS", "CC", "CXX", "OBJCXX", "CMAKE_GENERATOR",
                    "CMAKE_TOOLCHAIN_FILE", "CMAKE_PROJECT_INCLUDE", "CMAKE_PROJECT_TOP_LEVEL_INCLUDES", "CMAKE_ARGS",
                    "PIP_FIND_LINKS", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL", "PYTHONPATH", "PYTHONHOME"):
            env.pop(key, None)
        env.update(DEVELOPER_DIR=self.state["inputs"]["developer_dir"], MACOSX_DEPLOYMENT_TARGET="11.0",
                   CI="1", CCACHE_DISABLE="1", PYTHONDONTWRITEBYTECODE="1", PIP_NO_INDEX="1",
                   PIP_NO_CACHE_DIR="1", PIP_CONFIG_FILE="/dev/null", PIP_DISABLE_PIP_VERSION_CHECK="1", PIP_REQUIRE_VIRTUALENV="1")
        if sdk: env["SDKROOT"] = sdk
        else: env.pop("SDKROOT", None)
        return env

    def command(self, *args, capture=False, cwd=None):
        return self.runner.run(args, capture=capture, cwd=cwd).strip()

    def api(self, path):
        return json.loads(self.command("gh", "api", "--hostname", "github.com", "-H", "Accept: application/vnd.github+json",
                                      "-H", "X-GitHub-Api-Version: 2022-11-28", f"repos/{contract.REPO}/{path}", capture=True))

    def list_all(self, path, key):
        result, page = [], 1
        while True:
            separator = "&" if "?" in path else "?"
            batch = self.api(f"{path}{separator}per_page=100&page={page}")[key]
            result.extend(batch)
            if len(batch) < 100: return result
            page += 1

    def packaging(self):
        env = Path(self.state["inputs"]["packaging_env"])
        require((env / "bin/activate").is_file() and all((env / "bin" / name).is_file() and os.access(env / "bin" / name, os.X_OK)
                    for name in ("python3", "pip3", "dmgbuild")),
                "Supply --packaging-env with a prepared venv containing dmgbuild and pip; no software is installed by this tool")
        python = env / "bin/python3"
        record = json.loads(self.command(python, "-c", "import json,platform,sys;print(json.dumps([platform.machine(),sys.prefix,sys.base_prefix]))", capture=True))
        require(record[0] == "arm64" and record[1] != record[2] and Path(record[1]).resolve() == env.resolve(),
                "Packaging Python must be the selected native ARM64 virtual environment")
        self.command(python, "-m", "pip", "check")
        self.command(env / "bin/dmgbuild", "--help", capture=True)
        return {"packages": self.command(python, "-m", "pip", "freeze", "--all", capture=True),
                "python_sha256": contract.sha256(python.resolve()), "files": inventory(env)}

    def observe(self):
        require(platform.system() == "Darwin" and platform.machine() == "arm64", "Run prepare/resume using native ARM64 Python on macOS")
        for tool in ("git", "gh", "cmake", "make", "autoconf", "automake", "aclocal", "autoreconf", "glibtoolize",
                     "gettext", "msgfmt", "pkg-config", "python3", "m4", "perl", "patch", "tar", "bash", "xcrun", "xcodebuild", "codesign", "hdiutil", "lipo", "otool", "ar", "ranlib"):
            require(shutil.which(tool, path=self.runner.env.get("PATH")), f"Missing prerequisite '{tool}'; provision it explicitly and retry. No installation was attempted")
        require(self.command("python3", "-c", "import platform;print(platform.machine())", capture=True) == "arm64",
                "PATH python3 must be native ARM64; preserve /opt/homebrew/bin in PATH")
        self.command("gh", "auth", "status", "--hostname", "github.com")
        xcode = self.command("xcodebuild", "-version", capture=True)
        require(re.search(r"(?m)^Xcode 16\.4$", xcode), "Select an installed Xcode 16.4 with --developer-dir")
        sdk = Path(self.command("xcrun", "--sdk", "macosx", "--show-sdk-path", capture=True)).resolve()
        requested = self.state["inputs"]["sdkroot"]
        require(not requested or Path(requested).resolve() == sdk, "--sdkroot must resolve to the selected Xcode SDK")
        version = self.command("xcrun", "--sdk", "macosx", "--show-sdk-version", capture=True)
        require(version == "15.5" and sdk.is_dir(), "Existing validator requires SDK 15.5")
        self.runner.env = self.environment(str(sdk))
        result = {"developer_dir": self.state["inputs"]["developer_dir"], "xcode": xcode, "sdkroot": str(sdk), "sdk_version": version}
        compiler_hashes = {}
        for language, executable, key in (("C", "clang", "cc"), ("CXX", "clang++", "cxx"), ("OBJCXX", "clang++", "objcxx")):
            compiler = self.state["inputs"][key] or self.command("xcrun", "--find", executable, capture=True)
            compiler = str(invocation_path(compiler))
            details = self.command(compiler, "--version", capture=True)
            require("Apple clang version 17." in details, "Existing validator requires Apple Clang 17")
            result[language], result[language + "_version"] = compiler, details
            resolved = str(Path(compiler).resolve(strict=True))
            if resolved not in compiler_hashes: compiler_hashes[resolved] = contract.sha256(Path(resolved))
            result[language + "_resolved"] = resolved
            result[language + "_sha256"] = compiler_hashes[resolved]
        result["commands"] = {name: {"path": str(Path(shutil.which(name)).resolve()),
                                    "version": self.command(name, "--version", capture=True)}
                              for name in ("git", "gh", "cmake", "make", "autoconf", "automake", "glibtoolize", "pkg-config")}
        result["packaging_packages"] = self.packaging()
        helper = Path(self.state["inputs"]["dylibbundler"])
        require(helper.is_file() and os.access(helper, os.X_OK), "Supply --dylibbundler pointing to an existing native executable; build it explicitly first")
        require("arm64" in self.command("lipo", "-archs", helper, capture=True).split(), "dylibbundler must support native ARM64")
        result["dylibbundler"] = file_evidence(helper)
        return result

    def tag_identity(self):
        tag = f"{'v3.0-dev' if self.state['inputs']['release_number'] == 26 else 'v3.0.1' if self.state['inputs']['release_number'] == 28 else 'v3.0.0'}-W2MWS.{self.state['inputs']['release_number']}"
        source, candidate = self.state["inputs"]["source"], self.state["inputs"]["candidate"]
        require(self.command("git", "-C", source, "rev-parse", tag + "^{commit}", capture=True) == candidate, "Existing local release tag differs from candidate")
        obj = self.api("git/ref/tags/" + tag)["object"]
        for _ in range(10):
            if obj["type"] == "commit":
                require(obj["sha"] == candidate, "Existing remote release tag differs from candidate")
                return
            require(obj["type"] == "tag", "Invalid remote tag object")
            obj = self.api("git/tags/" + obj["sha"])["object"]
        raise RuntimeError("Too many nested annotated tags")

    def inspect_preflight(self, historical=False):
        print("Inspecting native prerequisites and toolchain...", flush=True)
        self.state["toolchain"] = self.observe()
        print("Verifying validator, candidate and existing tag identity...", flush=True)
        self.tag_identity()
        eligibility = self.release_eligibility(historical)
        self.validator()
        source, candidate = self.state["inputs"]["source"], self.state["inputs"]["candidate"]
        origin = self.command("git", "-C", source, "remote", "get-url", "origin", capture=True)
        require(origin in ("https://github.com/msteele999/freedv-gui.git", "https://github.com/msteele999/freedv-gui", "git@github.com:msteele999/freedv-gui.git"), "Source origin must be the canonical repository")
        cmake = self.command("git", "-C", source, "show", candidate + ":CMakeLists.txt", capture=True)
        require(re.search(r"set\(W2MWS_RELEASE_NUMBER " + str(self.state["inputs"]["release_number"]) + r"\)", cmake), "Candidate release counter differs from requested release")
        if self.state["inputs"]["release_number"] == 28:
            require(re.search(r"set\(PROJECT_VERSION 3\.0\.1\)", cmake), "Candidate project version differs from v6 profile")
        minimum = re.search(r"cmake_minimum_required\(VERSION ([0-9]+(?:\.[0-9]+)+)", cmake)
        observed = re.search(r"cmake version ([0-9]+(?:\.[0-9]+)+)", self.state["toolchain"]["commands"]["cmake"]["version"])
        require(minimum and observed and tuple(map(int, observed[1].split("."))) >= tuple(map(int, minimum[1].split("."))),
                "Installed CMake does not meet the candidate minimum; provision a compatible version explicitly")
        self.tag_identity()
        print("Inspecting CI metadata only (no payload downloads)..." if historical else "Verifying complete CI evidence; downloads are inspected, never executed.", flush=True)
        def download(artifact, stream):
            print(f"  Checking artifact {artifact['id']}: {artifact['name']}", flush=True)
            self.runner.run(["gh", "api", "--hostname", "github.com", f"repos/{contract.REPO}/actions/artifacts/{artifact['id']}/zip"], output=stream)
        if historical:
            report = contract.historical_metadata(candidate, self.state["inputs"]["windows_run_id"], self.state["inputs"]["linux_run_id"], api=self.api, list_all=self.list_all, profile=contract.release_profile(self.tag))
        else:
            report = contract.preflight(candidate, self.state["inputs"]["windows_run_id"], self.state["inputs"]["linux_run_id"],
                                        api=self.api, list_all=self.list_all, download_payload=download, profile=contract.release_profile(self.tag))
        report["release_eligibility"] = eligibility
        report["prerequisites"] = self.state["toolchain"]
        return report

    def preflight(self):
        report = self.inspect_preflight()
        for name, value in (("ci-preflight.json", report), ("ci-references.json", report["ci_artifact_references"])):
            path = self.root / name
            if path.exists() or path.is_symlink():
                require(path.is_file() and not path.is_symlink(), f"Unsafe previous preflight record: {path}")
                path.rename(self.root / "failed" / (uuid.uuid4().hex + "-" + name))
            atomic_json(path, value)

    def checkout_stage(self):
        if self.checkout.exists():
            require(not self.checkout.is_symlink(), "Unsafe checkout symlink")
            self.checkout.rename(self.root / "failed" / ("checkout-" + uuid.uuid4().hex))
        self.command("git", "clone", "--no-hardlinks", "--dissociate", "--config", "core.hooksPath=/dev/null", "--no-checkout", "--", self.state["inputs"]["source"], self.checkout)
        self.command("git", "-C", self.checkout, "remote", "set-url", "origin", "https://github.com/msteele999/freedv-gui.git")
        self.command("git", "-C", self.checkout, "checkout", "--detach", self.state["inputs"]["candidate"])
        helper = self.checkout / "macdylibbundler/dylibbundler"
        helper.parent.mkdir()
        shutil.copy2(self.state["inputs"]["dylibbundler"], helper)

    def configure(self):
        toolchain = self.state["toolchain"]
        options = dict(PROFILE, CMAKE_OSX_SYSROOT=toolchain["sdkroot"], CMAKE_C_COMPILER=toolchain["C"],
                       CMAKE_CXX_COMPILER=toolchain["CXX"], CMAKE_OBJCXX_COMPILER=toolchain["OBJCXX"],
                       CMAKE_AR="/usr/bin/ar", CMAKE_RANLIB="/usr/bin/ranlib")
        self.runner.run(["cmake", "-S", self.checkout, "-B", self.build, "-G", "Unix Makefiles"] +
                        [f"-D{key}={value}" for key, value in options.items()])
        verify_configuration(self.build, toolchain)
        packaging = self.build / "src/dmg-venv"
        if packaging.exists() or packaging.is_symlink():
            require(packaging.is_symlink() and packaging.resolve() == Path(self.state["inputs"]["packaging_env"]),
                    "Unexpected packaging environment already exists; inspect the failed configuration")
        else:
            packaging.symlink_to(self.state["inputs"]["packaging_env"], target_is_directory=True)

    def compile(self):
        verify_configuration(self.build, self.state["toolchain"])
        self.runner.run(["cmake", "--build", self.build, "--parallel", self.state["inputs"]["jobs"]])
        binary = self.build / "src/FreeDV.app/Contents/MacOS/FreeDV"
        require(set(self.command("lipo", "-archs", binary, capture=True).split()) == {"x86_64", "arm64"}, "Expected both application architectures")
        self.command("codesign", "--verify", "--deep", "--strict", self.build / "src/FreeDV.app")

    def package(self):
        generated = self.build / "src/FreeDV.dmg"
        if generated.exists():
            require(generated.is_file() and not generated.is_symlink(), "Unsafe generated DMG")
            generated.rename(self.root / "failed" / ("package-" + uuid.uuid4().hex + ".dmg"))
        require(self.packaging() == self.state["toolchain"]["packaging_packages"], "Packaging environment changed")
        print("Packaging uses the prepared venv with pip offline, no cache/index or upgrades.", flush=True)
        self.runner.run(["cmake", "--build", self.build, "--target", "release"])
        require(self.packaging() == self.state["toolchain"]["packaging_packages"], "Packaging packages changed unexpectedly")
        contract.validate_installer(generated, "macos")
        self.command("hdiutil", "verify", generated)
        target = self.root / "artifacts" / f"FreeDV-W2MWS.{self.state['inputs']['release_number']}-macos.dmg"
        if target.exists():
            require(file_evidence(target) == file_evidence(generated), "Canonical DMG collision; existing artifact preserved")
        else:
            with generated.open("rb") as source, target.open("xb") as output: shutil.copyfileobj(source, output)
            target.chmod(generated.stat().st_mode & 0o7777)
        require(contract.sha256(target) == contract.sha256(generated), "Copied DMG differs")
        atomic_json(self.root / "artifacts/SHA256.json", {target.name: contract.sha256(target)})
        combined = self.root / "logs" / ("build-and-package-" + uuid.uuid4().hex + ".log")
        with combined.open("xb") as output:
            for stage in STAGES:
                for attempt in self.state["stages"].get(stage, []):
                    log = self.root / attempt["log"]
                    if log.exists():
                        output.write(("\n=== " + log.name + " ===\n").encode())
                        with log.open("rb") as source: shutil.copyfileobj(source, output)
        self.state["build_log"] = str(combined.relative_to(self.root))

    def source_identity(self):
        candidate = self.state["inputs"]["candidate"]
        require(self.command("git", "-C", self.checkout, "rev-parse", "HEAD", capture=True) == candidate, "Isolated checkout HEAD changed")
        require(not self.command("git", "-C", self.checkout, "status", "--porcelain", "--untracked-files=normal", capture=True), "Isolated tracked source changed")
        return {"candidate": candidate, "helper": file_evidence(self.checkout / "macdylibbundler/dylibbundler")}

    def snapshot(self, stage):
        # Later stages supersede overlapping outputs with cumulative evidence.
        number = STAGES.index(stage)
        result = {"inputs_sha256": self.state["inputs_sha256"], "profile": PROFILE,
                  "ci-preflight": file_evidence(self.root / "ci-preflight.json"),
                  "ci-references": file_evidence(self.root / "ci-references.json")}
        if number >= 1: result["source"] = self.source_identity()
        if number >= 2:
            verify_configuration(self.build, self.state["toolchain"])
            result["configuration"] = {str(p.relative_to(self.build)): file_evidence(p) for p in
                (self.build / "CMakeCache.txt", self.build / "src/CMakeFiles/FreeDV.dir/flags.make")}
            result["packaging_link"] = file_evidence(self.build / "src/dmg-venv")
        if number >= 3:
            stable = {".a", ".dylib", ".so", ".o", ".obj", ".c", ".h", ".cpp", ".hpp", ".cc", ".mm", ".m", ".S", ".cmake", ".sh", ".py", ".txt", ".in", ".am", ".ac", ".patch", ".json"}
            names = {"CMakeCache.txt", "flags.make", "link.txt", "Makefile", "config.log", "config.status", "configure", "libtool"}
            result["build_inputs_outputs"] = inventory(self.build, lambda p: p.suffix in stable or p.name in names)
            result["bundle"] = inventory(self.build / "src/FreeDV.app")
        if number >= 4:
            result["artifacts"] = inventory(self.root / "artifacts")
            result["generated_dmg"] = file_evidence(self.build / "src/FreeDV.dmg")
            result["build_log"] = file_evidence(self.root / self.state["build_log"])
        return result

    def verify_completed(self):
        latest = None
        for stage in STAGES:
            records = [a for a in self.state["stages"].get(stage, []) if a["status"] == "complete"]
            if not records: break
            record = records[-1]
            path = self.root / record["evidence"]
            require(contract.sha256(path) == record["evidence_sha256"], f"{stage} checkpoint evidence changed")
            latest = (stage, json.loads(path.read_text()))
        if latest:
            require(self.snapshot(latest[0]) == latest[1], f"Stale {latest[0]} evidence; preserve this workspace and investigate. No automatic rebuilding will overwrite it")
        return latest[0] if latest else None

    def resume_preflight(self):
        self.release_eligibility()
        observed = self.observe()
        require(compatible_toolchain(self.state["toolchain"], observed), "Toolchain/prerequisites changed; preserve the existing build and review it before selecting a fresh workspace")
        extra = {key: value for key, value in observed.items() if key not in self.state["toolchain"]}
        upgrades = self.state.setdefault("toolchain_evidence_upgrades", [])
        if extra and (not upgrades or upgrades[-1]["additional_evidence"] != extra):
            upgrades.append({"observed_at": utc(), "additional_evidence": extra})
            self.save()
        self.tag_identity()
        report = contract.read_json(self.ci_files()[0])
        for platform in ("windows", "linux"):
            run, _ = contract.validate_ci_run(platform, str(report["ci_runs"][platform]["id"]), f"cmake-{platform}.yml",
                                              self.state["inputs"]["candidate"], self.api, self.list_all, profile=contract.release_profile(self.tag))
            require(all(run[k] == report["ci_runs"][platform][k] for k in report["ci_runs"][platform]), "CI run changed since preflight")
            records = [v for k, v in report["installers"].items() if k.startswith(platform + "-")]
            records += list(report["reference_evidence"][platform].values())
            for item in records:
                artifact = self.api(f"actions/artifacts/{item['artifact_id']}")
                contract.validate_artifact(artifact, run)
                require(artifact["digest"] == item["artifact_digest"], "CI artifact changed since preflight")

    @property
    def tag(self):
        return f"{'v3.0-dev' if self.state['inputs']['release_number'] == 26 else 'v3.0.1' if self.state['inputs']['release_number'] == 28 else 'v3.0.0'}-W2MWS.{self.state['inputs']['release_number']}"

    @property
    def dmg(self):
        return self.root / "artifacts" / f"FreeDV-W2MWS.{self.state['inputs']['release_number']}-macos.dmg"

    def own_path(self, relative):
        path = self.root / relative
        require(not Path(relative).is_absolute() and ".." not in Path(relative).parts and
                path.resolve().is_relative_to(self.root) and not path.is_symlink(), "Unsafe checkpoint path")
        return path

    def current(self, stage):
        return next((a for a in reversed(self.state["stages"].get(stage, [])) if a["status"] == "complete"), None)

    def invalidate(self, stage, reason):
        changed = False
        for name in DELIVERY_STAGES[DELIVERY_STAGES.index(stage):]:
            for attempt in self.state["stages"].get(name, []):
                if attempt["status"] == "complete":
                    attempt.update(status="invalidated", invalidated_at=utc(), reason=reason)
                    changed = True
        if changed: self.save()

    def ci_files(self):
        selected = self.state.get("release_ci")
        if not selected: return self.root / "ci-preflight.json", self.root / "ci-references.json"
        paths = [self.own_path(selected[key]) for key in ("report", "references")]
        require([contract.sha256(path) for path in paths] == selected["hashes"], "Refreshed CI evidence changed")
        return tuple(paths)

    def runtime_base(self):
        return {"application_version": f"{'3.0.0-dev' if self.state['inputs']['release_number'] == 26 else '3.0.1' if self.state['inputs']['release_number'] == 28 else '3.0.0'}-W2MWS.{self.state['inputs']['release_number']}",
                "build_commit": self.state["inputs"]["candidate"], "dmg_sha256": contract.sha256(self.dmg),
                "architecture": "arm64"}

    def validator(self):
        path = Path(self.state["inputs"]["validator_dir"]) / "validate_local_macos.py"
        require(path.is_file() and contract.sha256(path) == validator_contract(self.state["inputs"]["release_number"])[1], "External validator checksum differs from the approved profile checksum")
        return path

    def binding(self, stage):
        value = self.runtime_base()
        if DELIVERY_STAGES.index(stage) >= 1:
            runtime = self.current("attest")
            require(runtime, "Run attest with explicit operator confirmation first")
            runtime_sha = contract.sha256(self.own_path(runtime["result"]["report"]))
            require(runtime_sha == runtime["files"][0]["sha256"], "Runtime report changed")
            _, refs = self.ci_files()
            value.update(runtime_sha256=runtime_sha, ci_sha256=contract.sha256(refs),
                         build_log_sha256=contract.sha256(self.own_path(self.state["build_log"])),
                         validator_sha256=contract.sha256(self.validator()))
        if DELIVERY_STAGES.index(stage) >= 2:
            validation = self.current("validate")
            require(validation, "Run successful native validation first")
            manifest_sha = contract.sha256(self.own_path(validation["result"]["manifest"]))
            require(manifest_sha == validation["result"]["manifest_sha256"], "Native manifest changed")
            value["manifest_sha256"] = manifest_sha
        if stage == "dispatch":
            staged = self.current("stage")
            require(staged, "Stage and verify the release assets first")
            for item in staged["files"]:
                require(contract.sha256(self.own_path(item["path"])) == item["sha256"], "Staging receipt changed")
            value["staged"] = staged["result"]
        return digest(value)

    def recheck_delivery(self):
        for stage in DELIVERY_STAGES:
            attempt = self.current(stage)
            if not attempt: continue
            try:
                require(attempt["binding"] == self.binding(stage), f"{stage} input binding changed")
                for item in attempt["files"]:
                    require(contract.sha256(self.own_path(item["path"])) == item["sha256"], f"{stage} evidence changed")
                if stage == "attest": self.check_runtime(self.own_path(attempt["result"]["report"]))
                if stage == "validate": self.check_manifest(self.own_path(attempt["result"]["manifest"]))
            except (RuntimeError, OSError, ValueError, KeyError, TypeError) as error:
                self.invalidate(stage, str(error))

    def next_action(self):
        for stage in DELIVERY_STAGES:
            if stage == "dispatch" and any(a.get("intent", {}).get("possibly_sent") for a in self.state["stages"].get(stage, [])):
                return "assembly_run_recorded_not_assumed_successful" if self.current(stage) or any(a.get("reconciled_run_id") for a in self.state["stages"].get(stage, [])) else "dispatch_reconciliation_required"
            if not self.current(stage): return stage
        return "assembly_run_recorded_not_assumed_successful"

    def approval(self, action, details):
        print(json.dumps(details, indent=2, sort_keys=True), flush=True)
        phrase = f"APPROVE {action} {self.tag}"
        try: answer = input(f"Type exactly '{phrase}' to proceed: ")
        except (EOFError, OSError): answer = ""
        require(answer == phrase, f"Explicit {action.lower()} approval was not provided; no GitHub write was authorized")
        self.state["stages"][action.lower()][-1]["approval"] = {"action": action, "confirmed_at_utc": utc()}
        self.save()

    def attest(self, directory, args):
        require(args.operator.strip() and args.report_reference.strip() and args.architecture == "arm64",
                "Supply operator identification, runtime report reference and actual ARM64 test architecture")
        base = self.runtime_base()
        print(f"Testing attestation for {self.tag} candidate {base['build_commit']} DMG {base['dmg_sha256']}")
        for index, text in enumerate(CHECKLIST, 1): print(f"  {index}. {text}")
        phrase = f"ATTEST {self.tag} {base['dmg_sha256']} ALL 12 PASSED"
        try: answer = input(f"After actual testing, type exactly '{phrase}': ")
        except (EOFError, OSError): answer = ""
        require(answer == phrase, "Successful runtime testing was not explicitly confirmed")
        report = dict(base, status="reported_passed", executed_by_this_validator=False,
                      source=f"{args.operator.strip()} — {args.report_reference.strip()}", coverage=list(CHECKLIST),
                      waveform_modes=["RADEV1", "RADEV2"], reported_at_utc=utc())
        path = directory / "runtime-report.json"
        atomic_json(path, report)
        return {"report": str(path.relative_to(self.root)), "operator": args.operator.strip(),
                "reference": args.report_reference.strip()}, [path]

    def check_runtime(self, path):
        report = contract.read_json(path)
        expected = dict(self.runtime_base(), status="reported_passed", executed_by_this_validator=False,
                        coverage=list(CHECKLIST), waveform_modes=["RADEV1", "RADEV2"])
        require(set(report) == set(expected) | {"source", "reported_at_utc"} and
                all(report[key] == value for key, value in expected.items()) and report["source"].strip(), "Incomplete or stale runtime attestation")
        date = datetime.fromisoformat(report["reported_at_utc"].replace("Z", "+00:00"))
        require(date.utcoffset() is not None and date.utcoffset().total_seconds() == 0 and date <= datetime.now(timezone.utc), "Invalid runtime attestation UTC timestamp")
        return report

    def check_manifest(self, path):
        manifest = contract.read_json(path)
        base = self.runtime_base()
        _, refs = self.ci_files()
        runtime = self.current("attest")
        require(runtime, "Missing current attestation")
        runtime_path = self.own_path(runtime["result"]["report"])
        report = self.check_runtime(runtime_path)
        require(manifest["schema"] == "freedv-local-macos-validation" and manifest["schema_version"] == validator_contract(self.state["inputs"]["release_number"])[0] and
                manifest["status"] == "passed" and manifest["provenance_kind"] == "local" and
                manifest["validation_profile"] == f"w2mws-local-macos-release-v{validator_contract(self.state['inputs']['release_number'])[0]}" and
                manifest["validator"]["sha256"] == validator_contract(self.state["inputs"]["release_number"])[1] and
                manifest["expected_build_commit"] == base["build_commit"] == manifest["expected_release_commit"] and
                manifest["release_tag"] == self.tag and manifest["release_spec"]["release_type"] == "stable" and
                manifest["release_spec"]["application_version"] == base["application_version"] and
                manifest["release_spec"]["release_number"] == self.state["inputs"]["release_number"] and
                manifest["dmg"]["sha256"] == base["dmg_sha256"] == manifest["dmg"]["expected_sha256"] and
                manifest["dmg"]["filename"] == self.dmg.name and manifest["dmg"]["size"] == self.dmg.stat().st_size and
                manifest["final_integrity_rechecks_passed"] is True and
                manifest["complete_application_inventories_equal"] is True and
                manifest["built_packaged_binary_hashes_equal"] is True and
                manifest["ci_artifact_references"]["artifacts"] == contract.read_json(refs), "Native manifest identity/integrity mismatch")
        if manifest["schema_version"] == 6:
            dep = manifest["dependencies"]
            require(dep["expected_git_commits"]["backend"] == "01468cc4dc58e8a07af1451ae51c0504f085f27b" and
                    dep["backend_patch"]["base_commit"] == dep["expected_git_commits"]["backend"] and
                    dep["backend_patch"]["sha256"] == "37974508fdd5cff011230fb69a36160f075e2dbd5600ecf68063f9188aec037a" and
                    dep["reporter_test_server"]["commit"] == "d4f77fb0a125425d7fcd8d592ac2c4764e87f511" and
                    dep["reporter_test_server"]["declaration"]["sha256"] == contract.sha256(self.checkout / "test/gui/freedvtest/reporter.py"),
                    "Native v6 dependency/protocol provenance mismatch")
        native_runtime = manifest["runtime_testing"]
        require(native_runtime["evidence_input"]["sha256"] == contract.sha256(runtime_path) and
                all(native_runtime[key] == report[key] for key in ("architecture", "build_commit", "dmg_sha256", "application_version",
                    "reported_at_utc", "coverage", "waveform_modes", "status", "executed_by_this_validator")), "Native manifest runtime evidence differs")
        return manifest

    def validate_native(self, directory, args):
        validator = self.validator()
        runtime = self.own_path(self.current("attest")["result"]["report"])
        self.check_runtime(runtime)
        _, refs = self.ci_files()
        log = self.own_path(self.state["build_log"])
        log_hash = contract.sha256(log)
        output = directory / "native"
        command = [sys.executable, validator, "--release-type", "stable", "--release-number", self.state["inputs"]["release_number"],
                   "--tag", self.tag, "--checkout", self.checkout, "--expected-commit", self.state["inputs"]["candidate"],
                   "--build-dir", self.build, "--build-log", log, "--dmg", self.dmg, "--dmg-sha256", contract.sha256(self.dmg),
                   "--ci-artifact-references", refs, "--runtime-report", runtime, "--developer-dir", self.state["toolchain"]["developer_dir"],
                   "--output-dir", output]
        for option in ("opus_archive", "wxwidgets_archive"):
            value = getattr(args, option, None)
            if value: command.extend(["--" + option.replace("_", "-"), str(Path(value).expanduser().resolve(strict=True))])
        self.runner.run(command)
        require(contract.sha256(log) == log_hash, "Sealed build/package log changed")
        manifests = list(output.glob("*-local-validation.json"))
        require(len(manifests) == 1 and not manifests[0].is_symlink(), "Missing/ambiguous native manifest")
        self.check_manifest(manifests[0])
        sha = contract.sha256(manifests[0])
        asset = directory / f"stable{self.state['inputs']['release_number']}-local-validation-{sha}.json"
        with manifests[0].open("rb") as source, asset.open("xb") as target: shutil.copyfileobj(source, target)
        return {"manifest": str(asset.relative_to(self.root)), "manifest_sha256": sha}, [manifests[0], asset]

    def refresh_ci(self, windows, linux):
        require(windows and linux, "Supply both new Windows and Linux run IDs")
        directory = self.root / "delivery" / ("ci-" + uuid.uuid4().hex)
        directory.mkdir()
        def download(artifact, stream):
            print(f"  Verifying refreshed CI artifact {artifact['id']}: {artifact['name']}", flush=True)
            self.runner.run(["gh", "api", "--hostname", "github.com", f"repos/{contract.REPO}/actions/artifacts/{artifact['id']}/zip"], output=stream)
        report = contract.preflight(self.state["inputs"]["candidate"], windows, linux, api=self.api, list_all=self.list_all, download_payload=download, profile=contract.release_profile(self.tag))
        paths = [directory / "ci-preflight.json", directory / "ci-references.json"]
        atomic_json(paths[0], report)
        atomic_json(paths[1], report["ci_artifact_references"])
        self.invalidate("validate", "Explicit CI reference refresh")
        self.state["release_ci"] = {"report": str(paths[0].relative_to(self.root)), "references": str(paths[1].relative_to(self.root)),
                                    "hashes": [contract.sha256(path) for path in paths]}
        self.save()

    def release_record(self):
        matches = [item for item in self.list_all_releases() if item["tag_name"] == self.tag]
        require(len(matches) <= 1, "Multiple releases match this tag; manual review required")
        return matches[0] if matches else None

    def inspect_release(self, historical=False):
        release = self.release_record()
        if not historical and release:
            require(release["draft"] is True and release["prerelease"] is False,
                    "Published releases cannot be modified; production builds require an unpublished stable target. Use preflight --historical for inspection only")
        return release, {"mode": "historical_inspection" if historical else "production",
                "production_eligible": not historical, "release_id": release["id"] if release else None,
                "published": release is not None and release["draft"] is False}

    def release_eligibility(self, historical=False):
        return self.inspect_release(historical)[1]

    def draft(self):
        return self.inspect_release()[0]

    def list_all_releases(self):
        result, page = [], 1
        while True:
            batch = self.api(f"releases?per_page=100&page={page}")
            result.extend(batch)
            if len(batch) < 100: return result
            page += 1

    def assets(self, release):
        result = []
        page = 1
        while True:
            batch = self.api(f"releases/{release['id']}/assets?per_page=100&page={page}")
            result.extend(batch)
            if len(batch) < 100: break
            page += 1
        require(len({a["name"] for a in result}) == len(result), "Duplicate draft asset names")
        return {a["name"]: a for a in result}

    def compare_remote(self, asset, path, directory):
        require(asset["state"] == "uploaded" and asset["size"] == path.stat().st_size, "Incomplete or differing existing asset; preserve it and request manual review. No overwrite or deletion is permitted")
        copy = directory / ("asset-" + str(asset["id"]) + "-" + uuid.uuid4().hex)
        with copy.open("xb") as stream:
            self.runner.run(["gh", "api", "--hostname", "github.com", "-H", "Accept: application/octet-stream",
                             f"repos/{contract.REPO}/releases/assets/{asset['id']}"], output=stream)
        sha = contract.sha256(copy)
        require(sha == contract.sha256(path) and copy.stat().st_size == asset["size"], "Differing asset collision; existing asset was preserved")
        require(asset.get("digest") in (None, "sha256:" + sha), "Remote asset digest mismatch")
        return {key: asset.get(key) for key in ("id", "name", "size", "digest", "updated_at")} | {"sha256": sha}

    def stage_assets(self, directory, args):
        self.tag_identity()
        validation = self.current("validate")["result"]
        manifest = self.own_path(validation["manifest"])
        local = {self.dmg.name: self.dmg, manifest.name: manifest}
        draft = self.draft()
        existing = self.assets(draft) if draft else {}
        # Review every collision before the first write.
        for name, path in local.items():
            if name in existing: self.compare_remote(existing[name], path, directory)
        self.approval("STAGE", {"candidate": self.state["inputs"]["candidate"], "tag": self.tag,
                               "dmg_sha256": contract.sha256(self.dmg), "manifest_sha256": validation["manifest_sha256"],
                               "draft_id": draft["id"] if draft else None, "assets": list(local)})
        self.tag_identity()
        draft = self.draft()
        require(self.binding("stage") == self.state["stages"]["stage"][-1]["binding"], "Staging inputs changed during approval")
        self.check_manifest(manifest)
        if draft is None:
            notes = self.command("git", "-C", self.checkout, "show", self.state["inputs"]["candidate"] + ":docs/RELEASE_NOTES.md", capture=True)
            note_file = directory / "candidate-release-notes.md"
            note_file.write_text(notes, encoding="utf-8")
            self.runner.run(["gh", "release", "create", self.tag, "--repo", "github.com/" + contract.REPO, "--verify-tag", "--draft",
                             "--title", self.tag, "--notes-file", note_file])
            draft = self.draft()
            require(draft is not None, "Draft creation outcome is unknown; rerun stage to rediscover it safely")
        release_id = draft["id"]
        for name, path in local.items():
            self.tag_identity()
            current = self.draft()
            require(current and current["id"] == release_id, "Draft identity changed")
            available = self.assets(current)
            require(self.binding("stage") == self.state["stages"]["stage"][-1]["binding"], "Staging inputs changed before upload")
            if name in available: self.compare_remote(available[name], path, directory)
            else:
                # No --clobber. A concurrent collision fails instead of replacing data.
                self.runner.run(["gh", "release", "upload", self.tag, path, "--repo", "github.com/" + contract.REPO])
        receipt = self.verify_remote_assets(release_id, local, directory)
        path = directory / "staging-receipt.json"
        atomic_json(path, receipt)
        return receipt, [path]

    def verify_remote_assets(self, release_id, local, directory):
        self.tag_identity()
        current = self.draft()
        require(current and current["id"] == release_id, "Staged draft disappeared or changed")
        available = self.assets(current)
        records = {}
        for name, path in local.items():
            require(name in available, f"Missing staged asset: {name}")
            records[name] = self.compare_remote(available[name], path, directory)
        final = self.draft()
        require(final and final["id"] == release_id, "Draft changed during verification")
        self.tag_identity()
        return {"release_id": release_id, "assets": records}

    def reviewed_assembler(self, ref, revision):
        require(isinstance(revision, str) and re.fullmatch(r"[0-9a-f]{40}", revision),
                "Supply the explicitly reviewed full --assembler-revision and --assembler-ref")
        require(isinstance(ref, str) and ref.strip() == ref and ref and not ref.startswith("refs/"),
                "Supply an unambiguous branch or tag name for --assembler-ref")
        matches = []
        for kind in ("heads", "tags"):
            records = self.api(f"git/matching-refs/{kind}/" + quote(ref, safe=""))
            matches.extend(record for record in records if record["ref"] == f"refs/{kind}/{ref}")
        require(len(matches) == 1, "Assembler ref must name exactly one actual branch or tag, not an arbitrary commit or ambiguous name")
        record = matches[0]
        obj = record["object"]
        for _ in range(10):
            if obj["type"] == "commit": break
            require(obj["type"] == "tag", "Invalid assembler ref object")
            obj = self.api("git/tags/" + obj["sha"])["object"]
        require(obj["type"] == "commit" and obj["sha"] == revision, "Assembler ref differs from the explicitly reviewed revision")
        self.reviewed_ref_identity = {"ref": record["ref"], "object": record["object"], "commit": obj["sha"]}
        data = self.api(f"contents/.github/workflows/w2mws-release.yml?ref={revision}")
        require(data.get("encoding") == "base64" and ASSEMBLER_RUN_NAME in base64.b64decode(data["content"]).decode(),
                "Reviewed assembler lacks the Phase 4 run-correlation name; use a reviewed compatible revision")
        return self.api("actions/workflows/w2mws-release.yml")["id"]

    @staticmethod
    def run_matches_intent(run, intent):
        return (isinstance(run, dict) and type(run.get("id")) is int and run["id"] not in intent["before_ids"] and
                run.get("event") == "workflow_dispatch" and run.get("head_sha") == intent["revision"] and
                run.get("workflow_id") == intent["workflow_id"] and run.get("path") == ".github/workflows/w2mws-release.yml" and
                run.get("display_title") == intent["title"] and
                run.get("head_branch") == intent["ref"] and
                (run.get("repository") or {}).get("full_name") == contract.REPO and
                (run.get("head_repository") or {}).get("full_name") == contract.REPO and
                (run.get("actor") or {}).get("login") == intent["actor"])

    def matching_runs(self, intent):
        runs = self.list_all("actions/workflows/w2mws-release.yml/runs?event=workflow_dispatch", "workflow_runs")
        return [run for run in runs if self.run_matches_intent(run, intent)]

    def verified_intent(self, attempt):
        require(attempt.get("intent_file") and attempt.get("intent_sha256"),
                "Legacy/unsealed dispatch intent requires manual historical review; never redispatch it")
        path = self.own_path(attempt["intent_file"])
        require(contract.sha256(path) == attempt["intent_sha256"], "Historical dispatch intent file changed")
        intent = contract.read_json(path)
        require(intent == attempt["intent"] and intent.get("possibly_sent") is True and intent["repository"] == contract.REPO and
                intent["inputs"]["candidate_commit"] == self.state["inputs"]["candidate"] and
                intent["inputs"]["tag"] == self.tag and intent["inputs"]["macos_source"] == "local" and
                re.fullmatch(r"[0-9a-f]{64}", intent["inputs"]["macos_manifest_sha256"]) and
                re.fullmatch(r"[0-9a-f]{40}", intent["revision"]) and
                intent["approval"] == attempt["approval"] and intent["approval"]["action"] == "DISPATCH",
                "Historical dispatch intent identity changed")
        for item in attempt.get("files", []) + [record["file"] for record in attempt.get("reconciliations", [])]:
            require(contract.sha256(self.own_path(item["path"])) == item["sha256"], "Historical dispatch receipt changed")
        for record in attempt.get("reconciliations", []):
            receipt = contract.read_json(self.own_path(record["file"]["path"]))
            require(receipt["intent_sha256"] == attempt["intent_sha256"] and receipt["id"] == record["run_id"], "Historical reconciliation identity changed")
        if attempt.get("result"):
            require(len(attempt.get("files", [])) == 1 and
                    contract.read_json(self.own_path(attempt["files"][0]["path"])) == attempt["result"], "Original dispatch receipt identity changed")
        require(bool(attempt.get("response")) == bool(attempt.get("response_file") and attempt.get("response_sha256")), "Unsealed dispatch response")
        if attempt.get("response_file"):
            response = self.own_path(attempt["response_file"])
            require(contract.sha256(response) == attempt["response_sha256"], "Dispatch response changed")
            require(contract.read_json(response) == attempt["response"], "Dispatch response identity changed")
        return intent

    def record_dispatch(self, attempt, run, historical=False):
        receipt = {key: run.get(key) for key in ("id", "html_url", "head_sha", "head_branch", "workflow_id", "display_title", "event", "actor", "status", "conclusion")}
        receipt["meaning"] = "Dispatch/run identity only; assembly success has not been inferred"
        receipt["intent_sha256"] = attempt["intent_sha256"]
        receipt["correlation"] = "server_response" if attempt.get("response") else "operator_confirmed_historical_run"
        directory = self.own_path(attempt["directory"])
        path = directory / ("dispatch-receipt-" + uuid.uuid4().hex + ".json")
        atomic_json(path, receipt)
        evidence = {"path": str(path.relative_to(self.root)), "sha256": contract.sha256(path)}
        if historical:
            attempt.setdefault("reconciliations", []).append({"observed_at": utc(), "run_id": run["id"],
                "eligibility_restored": False, "file": evidence})
            # Deliberately preserve complete/ambiguous/invalidated status and original result.
            attempt["reconciled_run_id"] = run["id"]
            self.state["next_action"] = self.next_action()
        else:
            attempt.update(status="complete", result=receipt, files=[evidence])
        self.save()
        print(f"Assembler run recorded: {run.get('html_url', run['id'])}. This is not an assembly success claim.")
        return receipt, [path]

    def reconcile_dispatch(self, attempt, confirmed_run_id=None):
        intent = self.verified_intent(attempt)
        known = attempt.get("response", {}).get("workflow_run_id") or attempt.get("result", {}).get("id") or attempt.get("reconciled_run_id")
        if known is not None:
            require(type(known) is int and known > 0 and (confirmed_run_id is None or confirmed_run_id == known),
                    "Confirmed run differs from the retained dispatch receipt")
            run = self.api(f"actions/runs/{known}")
        elif confirmed_run_id is not None:
            run = self.api(f"actions/runs/{confirmed_run_id}")
        else:
            matches = self.matching_runs(intent)
            attempt.setdefault("reconciliation_lookups", []).append({"observed_at": utc(), "candidate_run_ids": [r["id"] for r in matches]})
            self.save()
            raise RuntimeError(f"Dispatch outcome is ambiguous; candidate run IDs: {[r['id'] for r in matches]}. Review GitHub, then use --reconcile --confirm-run-id ID. No second POST is permitted")
        require(self.run_matches_intent(run, intent), "Historical run does not match the approved dispatch intent")
        self.record_dispatch(attempt, run, historical=True)
        print("Historical reconciliation only: delivery eligibility was not restored.")

    def has_dispatch_intent(self):
        return any(a.get("intent", {}).get("possibly_sent") for a in self.state["stages"].get("dispatch", []))

    def historical_dispatch(self, args, lock_fd):
        require(digest(self.state["inputs"]) == self.state["inputs_sha256"], "Checkpoint configuration changed")
        self.runner = self.runner_factory(self.root / "logs/dispatch-reconciliation.log", self.environment(), lock_fd)
        sent = [a for a in self.state["stages"].get("dispatch", []) if a.get("intent", {}).get("possibly_sent")]
        require(sent, "No saved dispatch intent exists to reconcile")
        attempt, intent = sent[-1], sent[-1]["intent"]
        require(not args.assembler_ref or args.assembler_ref == intent["ref"], "Assembler ref differs from saved dispatch intent")
        require(not args.assembler_revision or args.assembler_revision == intent["revision"], "Assembler revision differs from saved dispatch intent")
        self.reconcile_dispatch(attempt, getattr(args, "confirm_run_id", None))

    def dispatch_assembler(self, directory, args):
        workflow_id = self.reviewed_assembler(args.assembler_ref, args.assembler_revision)
        ref_identity = self.reviewed_ref_identity
        staged = self.current("stage")["result"]
        manifest = self.own_path(self.current("validate")["result"]["manifest"])
        local = {self.dmg.name: self.dmg, manifest.name: manifest}
        require(self.verify_remote_assets(staged["release_id"], local, directory) == staged, "Staged asset identities changed")
        _, refs = self.ci_files()
        ci = contract.read_json(refs)
        inputs = {"tag": self.tag, "candidate_commit": self.state["inputs"]["candidate"],
                  "windows_run_id": str(ci["windows"]["run_id"]), "linux_run_id": str(ci["linux"]["run_id"]),
                  "macos_source": "local", "macos_manifest_asset": manifest.name,
                  "macos_manifest_sha256": contract.sha256(manifest), "macos_run_id": ""}
        self.approval("DISPATCH", {"assembler_ref": args.assembler_ref, "assembler_revision": args.assembler_revision,
                                   "macos_dmg_asset": self.dmg.name, **inputs})
        actor = json.loads(self.runner.run(["gh", "api", "--hostname", "github.com", "user"], capture=True))["login"]
        before = self.list_all("actions/workflows/w2mws-release.yml/runs?event=workflow_dispatch", "workflow_runs")
        title = f"Assemble {self.tag} | candidate {inputs['candidate_commit']} | macOS {inputs['macos_manifest_sha256']}"
        require(not any(run.get("display_title") == title and run.get("head_sha") == args.assembler_revision for run in before),
                "A matching assembler run already exists; review it manually instead of dispatching again")
        self.reviewed_assembler(args.assembler_ref, args.assembler_revision)
        require(ref_identity == self.reviewed_ref_identity, "Assembler ref identity changed during approval")
        require(self.verify_remote_assets(staged["release_id"], local, directory) == staged, "Staged assets changed before dispatch")
        attempt = self.state["stages"]["dispatch"][-1]
        require(attempt["binding"] == self.binding("dispatch"), "Dispatch inputs changed during approval")
        self.check_manifest(manifest)
        attempt["intent"] = {"possibly_sent": True, "created_at": utc(), "before_ids": [r["id"] for r in before],
                             "revision": args.assembler_revision, "ref": args.assembler_ref,
                             "repository": contract.REPO, "workflow_id": workflow_id, "title": title, "actor": actor, "inputs": inputs,
                             "ref_identity": ref_identity, "approval": attempt["approval"]}
        payload = directory / "dispatch-inputs.json"
        atomic_json(payload, {"ref": args.assembler_ref, "inputs": inputs})
        intent_path = directory / "dispatch-intent.json"
        atomic_json(intent_path, attempt["intent"])
        attempt.update(intent_file=str(intent_path.relative_to(self.root)), intent_sha256=contract.sha256(intent_path))
        self.save()  # Durable, sealed intent BEFORE the single non-idempotent POST.
        response_text = self.runner.run(["gh", "api", "--hostname", "github.com", "--method", "POST",
                         "-H", "Accept: application/vnd.github+json", "-H", f"X-GitHub-Api-Version: {DISPATCH_API_VERSION}",
                         f"repos/{contract.REPO}/actions/workflows/w2mws-release.yml/dispatches", "--input", payload], capture=True)
        if response_text.strip():
            response = json.loads(response_text)
            require(isinstance(response, dict) and type(response.get("workflow_run_id")) is int and response["workflow_run_id"] > 0,
                    "Malformed dispatch response; reconcile the saved intent without redispatching")
            response_path = directory / "dispatch-response.json"
            atomic_json(response_path, response)
            attempt.update(response=response, response_file=str(response_path.relative_to(self.root)), response_sha256=contract.sha256(response_path))
            self.save()
            run = self.api(f"actions/runs/{response['workflow_run_id']}")
            require(self.run_matches_intent(run, attempt["intent"]), "Returned workflow run does not match the approved dispatch intent")
            return self.record_dispatch(attempt, run)
        raise RuntimeError("Dispatch returned no run identity (legacy/empty response); use --reconcile to inspect. Never redispatch")

    def delivery_command(self, action, args, lock_fd):
        require(digest(self.state["inputs"]) == self.state["inputs_sha256"], "Checkpoint configuration changed")
        if action == "dispatch" and (args.reconcile or self.has_dispatch_intent()):
            self.historical_dispatch(args, lock_fd)
            return
        self.runner = self.runner_factory(self.root / "logs/delivery-checks.log", self.environment(self.state["toolchain"]["sdkroot"]), lock_fd)
        self.recheck_delivery()
        require(self.verify_completed() == "package", "Complete Phase 3 packaging first")
        self.resume_preflight()
        parent = {"attest": None, "validate": "attest", "stage": "validate", "dispatch": "stage"}[action]
        require(parent is None or self.current(parent), f"Complete {parent} first")
        binding = self.binding(action)
        self.invalidate(action, "Explicit new attempt")
        attempts = self.state["stages"].setdefault(action, [])
        for old in attempts:
            if old["status"] == "running": old.update(status="interrupted", finished_at=utc())
        number = max((old["number"] for old in attempts), default=0) + 1
        while True:
            directory = self.root / "delivery" / f"{action}-{number:03d}"
            log = self.root / "logs" / f"{action}-{number:03d}.log"
            require(not directory.is_symlink() and not log.is_symlink(), "Unsafe orphan attempt symlink")
            if not directory.exists() and not log.exists(): break
            self.state.setdefault("orphan_attempt_paths", []).append({"directory": str(directory.relative_to(self.root)),
                "log": str(log.relative_to(self.root)), "preserved_at": utc()})
            number += 1
        directory.mkdir()
        attempt = {"number": number, "status": "running", "started_at": utc(), "binding": binding,
                   "directory": str(directory.relative_to(self.root)), "log": str(log.relative_to(self.root))}
        attempts.append(attempt)
        self.save()
        self.runner = self.runner_factory(log, self.environment(self.state["toolchain"]["sdkroot"]), lock_fd)
        started = time.monotonic()
        print(f"[{action}] starting attempt {number}", flush=True)
        try:
            function = {"attest": self.attest, "validate": self.validate_native, "stage": self.stage_assets, "dispatch": self.dispatch_assembler}[action]
            result, files = function(directory, args)
            require(binding == self.binding(action), "Inputs changed during the operation")
            self.verify_completed()
            attempt.update(status="complete", result=result,
                           files=[{"path": str(path.relative_to(self.root)), "sha256": contract.sha256(path)} for path in files])
        except BaseException as error:
            attempt.update(status="ambiguous" if attempt.get("intent", {}).get("possibly_sent") else
                           "interrupted" if isinstance(error, KeyboardInterrupt) else "failed", error=str(error))
            print(f"[{action}] stopped: {error}. Log: {log}", flush=True)
            raise
        finally:
            attempt.update(finished_at=utc(), elapsed_seconds=round(time.monotonic() - started, 3))
            self.state["next_action"] = self.next_action()
            self.save()
        print(f"[{action}] completed in {attempt['elapsed_seconds']:.1f}s; next: {self.state['next_action']}")

    def execute(self, lock_fd):
        invocation_started = time.monotonic()
        require(digest(self.state["inputs"]) == self.state["inputs_sha256"], "Checkpoint configuration changed")
        self.runner = self.runner_factory(self.root / "logs/resume-checks.log", self.environment(), lock_fd)
        self.recheck_delivery()
        latest = self.verify_completed()
        if latest: self.resume_preflight()
        for stage in STAGES:
            attempts = self.state["stages"].setdefault(stage, [])
            if any(a["status"] == "complete" for a in attempts):
                print(f"[{stage}] verified; skipping completed stage", flush=True)
                continue
            for attempt in attempts:
                if attempt["status"] == "running": attempt.update(status="interrupted", finished_at=utc())
            attempt = {"number": len(attempts) + 1, "status": "running", "started_at": utc()}
            attempts.append(attempt)
            log = self.root / "logs" / f"{stage}-{attempt['number']:03d}.log"
            attempt["log"] = str(log.relative_to(self.root))
            self.save()
            self.runner = self.runner_factory(log, self.environment(self.state.get("toolchain", {}).get("sdkroot")), lock_fd)
            started = time.monotonic()
            print(f"[{stage}] starting attempt {attempt['number']}", flush=True)
            try:
                getattr(self, "checkout_stage" if stage == "checkout" else "compile" if stage == "build" else stage)()
                evidence = self.root / "evidence" / f"{stage}-{attempt['number']:03d}.json"
                atomic_json(evidence, self.snapshot(stage))
                attempt.update(status="complete", evidence=str(evidence.relative_to(self.root)), evidence_sha256=contract.sha256(evidence))
            except BaseException as error:
                attempt.update(status="interrupted" if isinstance(error, KeyboardInterrupt) else "failed", error=str(error))
                print(f"[{stage}] stopped: {error}. Preserved log: {log}", flush=True)
                raise
            finally:
                attempt.update(finished_at=utc(), elapsed_seconds=round(time.monotonic() - started, 3))
                self.save()
            print(f"[{stage}] completed in {attempt['elapsed_seconds']:.1f}s", flush=True)
        target = self.root / "artifacts" / f"FreeDV-W2MWS.{self.state['inputs']['release_number']}-macos.dmg"
        action = self.next_action()
        if self.state.get("next_action") != action:
            self.state["next_action"] = action
            self.save()
        print(f"Build preparation complete ({time.monotonic() - invocation_started:.1f}s this invocation): {target}\nSHA256: {contract.sha256(target)}\nSTOP: next explicit action is {action}. No runtime testing or assembly success is inferred from this build.", flush=True)


def automation_identity(revision, release_number=26):
    identity = contract.trusted_local_contract(revision)
    repo = Path(__file__).resolve().parents[2]
    source = subprocess.check_output(["git", "-C", str(repo), "show", f"{revision}:{SCRIPT}"])
    require(source == Path(__file__).read_bytes(), "Orchestrator differs from the reviewed automation revision")
    workflow = subprocess.check_output(["git", "-C", str(repo), "show", f"{revision}:.github/workflows/w2mws-release.yml"])
    tree = ast.parse(textwrap.dedent(workflow.decode().split("        run: |\n", 1)[1]))
    assignment = next(n for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "LOCAL_VALIDATOR_SHA256" for t in n.targets))
    schema, approved = validator_contract(release_number)
    checksums = ast.literal_eval(assignment.value)
    require(checksums.get(schema) == approved, "Reviewed automation does not bind the approved release-profile validator")
    identity.update(orchestrator_sha256=hashlib.sha256(source).hexdigest(), validator_sha256=checksums[schema])
    return identity


def accept_automation(release, revision=None):
    old = release.state["inputs"]["automation"]
    active = release.state.get("active_automation", old)
    identity = automation_identity(revision or active["automation_revision"], release.state["inputs"]["release_number"])
    require(identity["validator_sha256"] == validator_contract(release.state["inputs"]["release_number"])[1], "Automation must retain the approved profile validator")
    if identity != active:
        require(revision, "Pass an explicit reviewed --automation-revision for an automation upgrade")
        repo = Path(__file__).resolve().parents[2]
        for path, key in ((SCRIPT, "orchestrator_sha256"), (contract.MODULE_PATH, "sha256")):
            source = subprocess.check_output(["git", "-C", str(repo), "show", f"{old['automation_revision']}:{path}"])
            require(hashlib.sha256(source).hexdigest() == old[key], "Historical build automation identity changed")
        release.invalidate("validate", "Explicit reviewed delivery automation upgrade")
        release.state.setdefault("automation_history", []).append({"previous": active, "accepted": identity, "accepted_at": utc()})
        release.state["active_automation"] = identity
        release.save()


def inspection_log():
    root = Path.home() / "Library/Logs/FreeDV-W2MWS/native-release-preflight"
    require(not root.is_symlink(), "Inspection log directory must not be a symlink")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    directory = Path(tempfile.mkdtemp(prefix="inspection-", dir=root))
    path = directory / "inspection.log"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(descriptor)
    return path


def setup_inputs(args, workspace):
    require(platform.system() == "Darwin" and platform.machine() == "arm64", "Use native ARM64 Python on macOS")
    if not getattr(args, "historical", False):
        require(not workspace.exists(), "Workspace already exists; use status/resume or choose a new path. Nothing was overwritten")
    contract.same_source(args.candidate, args.candidate)
    require(args.release_number >= 26 and args.jobs > 0 and args.min_free_gb > 0, "Invalid release number, job count or disk-space requirement")
    require(shutil.which("git"), "Missing prerequisite git; install/configure Command Line Tools explicitly first")
    identity = automation_identity(args.automation_revision, args.release_number)
    validator = Path(args.validator_dir).expanduser().resolve() / "validate_local_macos.py"
    require(validator.is_file() and contract.sha256(validator) == identity["validator_sha256"], "Provide the exact approved external profile validator; it will not be executed")
    require(workspace.parent.is_dir(), "Create the workspace parent explicitly first")
    if not getattr(args, "historical", False):
        require(shutil.disk_usage(workspace.parent).free >= args.min_free_gb * 1024 ** 3, "Insufficient free space; free space or explicitly adjust --min-free-gb")
    inputs = vars(args).copy()
    del inputs["command"]
    for key in ("source", "workspace", "packaging_env", "dylibbundler", "validator_dir", "developer_dir", "sdkroot", "cc", "cxx", "objcxx"):
        if inputs[key]: inputs[key] = str(invocation_path(inputs[key]) if key in ("cc", "cxx", "objcxx") else Path(inputs[key]).expanduser().resolve())
    inputs["automation"] = identity
    source_path = Path(inputs["source"])
    require(source_path.is_dir() and not workspace.is_relative_to(source_path) and not source_path.is_relative_to(workspace),
            "Use a dedicated workspace outside existing source checkouts")
    return inputs


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for setup in ("prepare", "preflight"):
        prepare = commands.add_parser(setup)
        for name in ("candidate", "windows-run-id", "linux-run-id", "automation-revision", "source", "workspace", "packaging-env", "dylibbundler", "validator-dir"):
            prepare.add_argument("--" + name, required=True)
        prepare.add_argument("--release-number", type=int, required=True)
        prepare.add_argument("--developer-dir", default="/Applications/Xcode_16.4.app/Contents/Developer")
        prepare.add_argument("--sdkroot")
        for name in ("cc", "cxx", "objcxx"): prepare.add_argument("--" + name)
        prepare.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
        prepare.add_argument("--min-free-gb", type=float, default=20)
        if setup == "preflight":
            prepare.add_argument("--historical", action="store_true", help="Inspect historical evidence; never declare production eligibility")
    for name in ("status", "resume") + DELIVERY_STAGES:
        command = commands.add_parser(name)
        command.add_argument("--workspace", required=True)
        command.add_argument("--automation-revision", help="Explicit reviewed automation upgrade; preserves original build identity")
        if name in ("resume", "validate"):
            command.add_argument("--windows-run-id")
            command.add_argument("--linux-run-id")
        if name == "attest":
            command.add_argument("--operator", required=True)
            command.add_argument("--report-reference", required=True)
            command.add_argument("--architecture", required=True, choices=("arm64",))
        if name == "validate":
            command.add_argument("--opus-archive")
            command.add_argument("--wxwidgets-archive")
        if name == "dispatch":
            command.add_argument("--assembler-ref")
            command.add_argument("--assembler-revision")
            command.add_argument("--reconcile", action="store_true")
            command.add_argument("--confirm-run-id", type=int, help="Explicitly reviewed run after a lost/legacy response; only with --reconcile")
    args = parser.parse_args(argv)
    if args.command == "dispatch":
        require(args.confirm_run_id is None or (args.reconcile and args.confirm_run_id > 0), "--confirm-run-id requires --reconcile and a positive run ID")
    requested = Path(args.workspace).expanduser()
    require(not requested.is_symlink(), "Workspace must not be a symlink")
    workspace = requested.resolve()
    if args.command == "preflight":
        started = time.monotonic()
        log = inspection_log()
        print(f"Detailed inspection diagnostics: {log}", flush=True)
        try:
            inputs = setup_inputs(args, workspace)
            release = Release(workspace, {"inputs": inputs})
            release.runner = Runner(log, release.environment())
            report = release.inspect_preflight(args.historical)
            summary = {"mode": "historical_metadata" if args.historical else "production_preflight",
                "status": report["status"], "payload_verification": "not_performed" if args.historical else "passed",
                "production_eligible": report["release_eligibility"]["production_eligible"],
                "candidate": inputs["candidate"], "ci_runs": report.get("ci_runs", {}),
                "elapsed_seconds": round(time.monotonic() - started, 3), "diagnostic_log": str(log),
                "workspace_created": False, "build_started": False}
            print(json.dumps(summary, indent=2))
        except BaseException as error:
            with log.open("a", encoding="utf-8") as diagnostics: diagnostics.write(f"\nInspection failed: {type(error).__name__}: {error}\n")
            print(f"Inspection failed: {error}. Detailed diagnostics retained: {log}", file=sys.stderr)
            raise
        return
    if args.command == "prepare":
        inputs = setup_inputs(args, workspace)
        workspace.mkdir()
        for name in ("logs", "evidence", "checkpoints", "artifacts", "failed"): (workspace / name).mkdir()
        state = {"schema": "w2mws-native-build", "schema_version": 1, "workspace": str(workspace),
                 "inputs": inputs, "inputs_sha256": digest(inputs), "sequence": 0, "stages": {}, "created_at": utc()}
        atomic_json(workspace / "state.json", state)
    else:
        require(workspace.is_dir(), "Workspace does not exist")
        state = json.loads((workspace / "state.json").read_text())
    require(state.get("schema") == "w2mws-native-build" and state.get("schema_version") == 1 and state.get("workspace") == str(workspace), "Not an owned native release workspace")
    with locked(workspace) as descriptor:
        require(not (workspace / "state.json").is_symlink(), "Unsafe state symlink")
        state = json.loads((workspace / "state.json").read_text())
        require(state.get("workspace") == str(workspace) and state.get("schema") == "w2mws-native-build" and state.get("schema_version") == 1, "Workspace identity changed")
        historical = args.command == "dispatch" and (args.reconcile or any(
            a.get("intent", {}).get("possibly_sent") for a in state["stages"].get("dispatch", [])))
        for name in (("logs", "checkpoints") if historical else ("logs", "evidence", "checkpoints", "artifacts", "failed")):
            path = workspace / name
            require(path.is_dir() and not path.is_symlink(), f"Unsafe workspace directory: {path}")
        require(not (workspace / "checkout").is_symlink() and not (workspace / "checkout/build_osx").is_symlink(), "Unsafe checkout/build symlink")
        delivery = workspace / "delivery"
        require(not delivery.is_symlink(), "Unsafe delivery directory")
        delivery.mkdir(exist_ok=True)
        release = Release(workspace, state)
        if args.command == "status":
            require(digest(state["inputs"]) == state["inputs_sha256"], "Checkpoint configuration changed")
            release.runner = Runner(workspace / "logs/status.log", release.environment(state.get("toolchain", {}).get("sdkroot")), descriptor)
            release.recheck_delivery()
            latest = release.verify_completed()
            state["next_action"] = release.next_action() if latest == "package" else "resume"
            summary = {stage: {"attempts": len(attempts), "last_status": attempts[-1]["status"],
                              "elapsed_seconds": attempts[-1].get("elapsed_seconds"), "log": attempts[-1]["log"]}
                       for stage, attempts in state["stages"].items() if attempts}
            print(json.dumps({"last_verified_stage": latest, "candidate": state["inputs"]["candidate"],
                              "next_action": state.get("next_action"), "stages": summary}, indent=2))
        else:
            accept_automation(release, getattr(args, "automation_revision", None))
            if not historical: release.validator()
            if args.command in ("resume", "validate") and (args.windows_run_id or args.linux_run_id):
                release.runner = Runner(workspace / "logs/ci-refresh.log", release.environment(state.get("toolchain", {}).get("sdkroot")), descriptor)
                require(release.verify_completed(), "Complete build preflight before refreshing CI references")
                release.refresh_ci(args.windows_run_id, args.linux_run_id)
            if args.command in ("prepare", "resume"):
                release.execute(descriptor)
            else:
                release.delivery_command(args.command, args, descriptor)


def interrupted(_signum, _frame):
    raise KeyboardInterrupt("termination requested")


if __name__ == "__main__":
    try:
        signal.signal(signal.SIGTERM, interrupted)
        main()
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        print(f"Release preparation stopped: {error or 'interrupted'}. Existing evidence is preserved.", file=sys.stderr)
        raise SystemExit(1)
