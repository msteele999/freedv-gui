"""Native macOS release preparation through the human-testing checkpoint only.

Requires a reviewed automation commit, existing candidate/tag, prebuilt
macdylibbundler and a pre-provisioned venv containing dmgbuild and pip.
No runtime attestation, native validator execution or release writes occur.
"""
import argparse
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
import time
import uuid

import verification as contract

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


class Runner:
    """Drain both streams, retain complete logs, and print periodic progress."""
    def __init__(self, log, env, lock_fd=None):
        self.log, self.env, self.lock_fd = log, env, lock_fd

    def run(self, args, *, cwd=None, capture=False, output=None):
        args = [str(arg) for arg in args]
        print("  " + shlex.join(args), flush=True)
        started = time.monotonic()
        captured = bytearray()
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
                    for key, _ in selector.select(timeout=1):
                        data = os.read(key.fileobj.fileno(), 65536)
                        if not data:
                            selector.unregister(key.fileobj)
                            key.fileobj.close()
                            continue
                        log.write(data)
                        log.flush()
                        if capture and key.data == "stdout": captured.extend(data)
                    now = time.monotonic()
                    if now - heartbeat >= 10:
                        print(f"  Still running ({now - started:.0f}s); log: {self.log}", flush=True)
                        heartbeat = now
                    if proc.poll() is not None:
                        exited = exited or now
                        require(now - exited < 5, "Command exited with undrained child output; inspect the log")
                code = proc.wait()
                log.write(f"\n[exit={code}, elapsed={time.monotonic() - started:.2f}s]\n".encode())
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
        require(Path(cache.get(f"CMAKE_{language}_COMPILER", "")).resolve() == Path(toolchain[language]), f"Unexpected {language} compiler")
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
            compiler = str(Path(compiler).resolve())
            details = self.command(compiler, "--version", capture=True)
            require("Apple clang version 17." in details, "Existing validator requires Apple Clang 17")
            result[language], result[language + "_version"] = compiler, details
            if compiler not in compiler_hashes: compiler_hashes[compiler] = contract.sha256(Path(compiler))
            result[language + "_sha256"] = compiler_hashes[compiler]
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
        tag = f"v3.0-dev-W2MWS.{self.state['inputs']['release_number']}"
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

    def preflight(self):
        self.state["toolchain"] = self.observe()
        source, candidate = self.state["inputs"]["source"], self.state["inputs"]["candidate"]
        origin = self.command("git", "-C", source, "remote", "get-url", "origin", capture=True)
        require(origin in ("https://github.com/msteele999/freedv-gui.git", "https://github.com/msteele999/freedv-gui", "git@github.com:msteele999/freedv-gui.git"), "Source origin must be the canonical repository")
        cmake = self.command("git", "-C", source, "show", candidate + ":CMakeLists.txt", capture=True)
        require(re.search(r"set\(W2MWS_RELEASE_NUMBER " + str(self.state["inputs"]["release_number"]) + r"\)", cmake), "Candidate release counter differs from requested release")
        minimum = re.search(r"cmake_minimum_required\(VERSION ([0-9]+(?:\.[0-9]+)+)", cmake)
        observed = re.search(r"cmake version ([0-9]+(?:\.[0-9]+)+)", self.state["toolchain"]["commands"]["cmake"]["version"])
        require(minimum and observed and tuple(map(int, observed[1].split("."))) >= tuple(map(int, minimum[1].split("."))),
                "Installed CMake does not meet the candidate minimum; provision a compatible version explicitly")
        self.tag_identity()
        print("Verifying complete CI evidence; downloads are inspected, never executed.", flush=True)
        def download(artifact, stream):
            print(f"  Checking artifact {artifact['id']}: {artifact['name']}", flush=True)
            self.runner.run(["gh", "api", "--hostname", "github.com", f"repos/{contract.REPO}/actions/artifacts/{artifact['id']}/zip"], output=stream)
        report = contract.preflight(candidate, self.state["inputs"]["windows_run_id"], self.state["inputs"]["linux_run_id"],
                                    api=self.api, list_all=self.list_all, download_payload=download)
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
        require(self.observe() == self.state["toolchain"], "Toolchain/prerequisites changed; use a new workspace")
        self.tag_identity()
        report = json.loads((self.root / "ci-preflight.json").read_text())
        for platform in ("windows", "linux"):
            run, _ = contract.validate_ci_run(platform, self.state["inputs"][platform + "_run_id"], f"cmake-{platform}.yml",
                                              self.state["inputs"]["candidate"], self.api, self.list_all)
            require(all(run[k] == report["ci_runs"][platform][k] for k in report["ci_runs"][platform]), "CI run changed since preflight")
            records = [v for k, v in report["installers"].items() if k.startswith(platform + "-")]
            records += list(report["reference_evidence"][platform].values())
            for item in records:
                artifact = self.api(f"actions/artifacts/{item['artifact_id']}")
                contract.validate_artifact(artifact, run)
                require(artifact["digest"] == item["artifact_digest"], "CI artifact changed since preflight")

    def execute(self, lock_fd):
        invocation_started = time.monotonic()
        require(digest(self.state["inputs"]) == self.state["inputs_sha256"], "Checkpoint configuration changed")
        self.runner = self.runner_factory(self.root / "logs/resume-checks.log", self.environment(), lock_fd)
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
        if self.state.get("next_action") != "human_runtime_testing_both_modes":
            self.state["next_action"] = "human_runtime_testing_both_modes"
            self.save()
        print(f"Build preparation complete ({time.monotonic() - invocation_started:.1f}s this invocation): {target}\nSHA256: {contract.sha256(target)}\nSTOP: human runtime testing of BOTH RADEV1 and RADEV2 is required. Native validation has not been executed.", flush=True)


def automation_identity(revision):
    identity = contract.trusted_local_contract(revision)
    repo = Path(__file__).resolve().parents[2]
    source = subprocess.check_output(["git", "-C", str(repo), "show", f"{revision}:{SCRIPT}"])
    require(source == Path(__file__).read_bytes(), "Orchestrator differs from the reviewed automation revision")
    workflow = subprocess.check_output(["git", "-C", str(repo), "show", f"{revision}:.github/workflows/w2mws-release.yml"])
    tree = ast.parse(textwrap.dedent(workflow.decode().split("        run: |\n", 1)[1]))
    assignment = next(n for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "LOCAL_VALIDATOR_SHA256" for t in n.targets))
    identity.update(orchestrator_sha256=hashlib.sha256(source).hexdigest(), validator_sha256=ast.literal_eval(assignment.value)[4])
    return identity


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    for name in ("candidate", "windows-run-id", "linux-run-id", "automation-revision", "source", "workspace", "packaging-env", "dylibbundler", "validator-dir"):
        prepare.add_argument("--" + name, required=True)
    prepare.add_argument("--release-number", type=int, required=True)
    prepare.add_argument("--developer-dir", default="/Applications/Xcode_16.4.app/Contents/Developer")
    prepare.add_argument("--sdkroot")
    for name in ("cc", "cxx", "objcxx"): prepare.add_argument("--" + name)
    prepare.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    prepare.add_argument("--min-free-gb", type=float, default=20)
    for name in ("status", "resume"):
        command = commands.add_parser(name)
        command.add_argument("--workspace", required=True)
    args = parser.parse_args(argv)
    requested = Path(args.workspace).expanduser()
    require(not requested.is_symlink(), "Workspace must not be a symlink")
    workspace = requested.resolve()
    if args.command == "prepare":
        require(platform.system() == "Darwin" and platform.machine() == "arm64", "Use native ARM64 Python on macOS")
        require(not workspace.exists(), "Workspace already exists; use status/resume or choose a new path. Nothing was overwritten")
        contract.same_source(args.candidate, args.candidate)
        require(args.release_number >= 26 and args.jobs > 0 and args.min_free_gb > 0, "Invalid release number, job count or disk-space requirement")
        require(shutil.which("git"), "Missing prerequisite git; install/configure Command Line Tools explicitly first")
        identity = automation_identity(args.automation_revision)
        validator = Path(args.validator_dir).expanduser().resolve() / "validate_local_macos.py"
        require(validator.is_file() and contract.sha256(validator) == identity["validator_sha256"], "Provide the exact approved external native v4 validator; it will not be executed")
        require(workspace.parent.is_dir(), "Create the workspace parent explicitly first")
        require(shutil.disk_usage(workspace.parent).free >= args.min_free_gb * 1024 ** 3, "Insufficient free space; free space or explicitly adjust --min-free-gb")
        inputs = vars(args).copy()
        del inputs["command"]
        for key in ("source", "workspace", "packaging_env", "dylibbundler", "validator_dir", "developer_dir", "sdkroot", "cc", "cxx", "objcxx"):
            if inputs[key]: inputs[key] = str(Path(inputs[key]).expanduser().resolve())
        inputs["automation"] = identity
        source_path = Path(inputs["source"])
        require(source_path.is_dir() and not workspace.is_relative_to(source_path) and not source_path.is_relative_to(workspace),
                "Use a dedicated workspace outside existing source checkouts")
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
        for name in ("logs", "evidence", "checkpoints", "artifacts", "failed"):
            path = workspace / name
            require(path.is_dir() and not path.is_symlink(), f"Unsafe workspace directory: {path}")
        require(not (workspace / "checkout").is_symlink() and not (workspace / "checkout/build_osx").is_symlink(), "Unsafe checkout/build symlink")
        release = Release(workspace, state)
        if args.command == "status":
            require(digest(state["inputs"]) == state["inputs_sha256"], "Checkpoint configuration changed")
            release.runner = Runner(workspace / "logs/status.log", release.environment(state.get("toolchain", {}).get("sdkroot")), descriptor)
            latest = release.verify_completed()
            summary = {stage: {"attempts": len(attempts), "last_status": attempts[-1]["status"],
                              "elapsed_seconds": attempts[-1].get("elapsed_seconds"), "log": attempts[-1]["log"]}
                       for stage, attempts in state["stages"].items() if attempts}
            print(json.dumps({"last_verified_stage": latest, "candidate": state["inputs"]["candidate"],
                              "next_action": state.get("next_action"), "stages": summary}, indent=2))
        else:
            require(automation_identity(state["inputs"]["automation_revision"]) == state["inputs"]["automation"], "Reviewed automation changed")
            validator = Path(state["inputs"]["validator_dir"]) / "validate_local_macos.py"
            require(contract.sha256(validator) == state["inputs"]["automation"]["validator_sha256"], "Approved validator changed")
            release.execute(descriptor)


def interrupted(_signum, _frame):
    raise KeyboardInterrupt("termination requested")


if __name__ == "__main__":
    try:
        signal.signal(signal.SIGTERM, interrupted)
        main()
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError, KeyboardInterrupt) as error:
        print(f"Release preparation stopped: {error or 'interrupted'}. Existing evidence is preserved.", file=sys.stderr)
        raise SystemExit(1)
