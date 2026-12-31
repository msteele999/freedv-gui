"""Mock-only native build orchestration tests; no build or network commands."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/release"))
import native_macos_release as native


class FakeRunner:
    calls = []
    failure = None
    interrupt = False
    def __init__(self, log, env, lock_fd=None): self.log, self.env = log, env
    def run(self, args, *, capture=False, cwd=None, output=None):
        args = [str(a) for a in args]
        self.calls.append(args)
        with self.log.open("a") as stream: stream.write("COMMAND " + repr(args) + "\n")
        if output is not None: output.write(b"mock download"); return ""
        if args[:2] == ["lipo", "-archs"]: return "x86_64 arm64"
        if args[:2] == ["cmake", "--build"]:
            build = Path(args[2])
            stage = "package" if "--target" in args else "build"
            if self.failure == stage:
                if stage == "package": (build / "src/FreeDV.dmg").write_bytes(b"partial failed DMG")
                if self.interrupt: raise KeyboardInterrupt()
                raise RuntimeError("mock command failure")
            if stage == "build":
                binary = build / "src/FreeDV.app/Contents/MacOS/FreeDV"
                binary.parent.mkdir(parents=True, exist_ok=True)
                binary.write_bytes(b"mock universal executable")
                (build / "libtest.a").write_bytes(b"mock archive")
            else:
                (build / "src/FreeDV.dmg").write_bytes(b"koly" + b"0" * 508)
        return ""


class SandboxRelease(native.Release):
    operations = []
    def observe(self): return dict(self.state["fixture_toolchain"])
    def packaging(self): return self.state["toolchain"]["packaging_packages"]
    def preflight(self):
        self.operations.append("preflight")
        self.state["toolchain"] = self.observe()
        native.atomic_json(self.root / "ci-preflight.json", {"passed": True})
        native.atomic_json(self.root / "ci-references.json", {"windows": {}, "linux": {}})
    def resume_preflight(self):
        native.require(self.observe() == self.state["toolchain"], "Toolchain/prerequisites changed")
    def checkout_stage(self):
        self.operations.append("checkout")
        self.checkout.mkdir()
        (self.checkout / "HEAD").write_text(self.state["inputs"]["candidate"])
        helper = self.checkout / "macdylibbundler/dylibbundler"
        helper.parent.mkdir()
        helper.write_bytes(b"helper")
    def configure(self):
        self.operations.append("configure")
        self.build.mkdir()
        flags = self.build / "src/CMakeFiles/FreeDV.dir/flags.make"
        flags.parent.mkdir(parents=True)
        tc = self.state["toolchain"]
        values = dict(native.PROFILE, CMAKE_OSX_SYSROOT=tc["sdkroot"], CMAKE_GENERATOR="Unix Makefiles",
                      CMAKE_C_COMPILER=tc["C"], CMAKE_CXX_COMPILER=tc["CXX"], CMAKE_OBJCXX_COMPILER=tc["OBJCXX"],
                      CMAKE_CACHE_MAJOR_VERSION="4", CMAKE_CACHE_MINOR_VERSION="0", CMAKE_CACHE_PATCH_VERSION="0")
        (self.build / "CMakeCache.txt").write_text("".join(f"{k}:STRING={v}\n" for k, v in values.items()))
        options = f"-arch x86_64 -arch arm64 -isysroot {tc['sdkroot']} -mmacosx-version-min=11.0"
        flags.write_text(f"C_FLAGS = {options}\nCXX_FLAGS = {options}\n")
        compiler_dir = self.build / "CMakeFiles/4.0.0"
        compiler_dir.mkdir(parents=True)
        for language in ("C", "CXX", "OBJCXX"):
            (compiler_dir / f"CMake{language}Compiler.cmake").write_text(
                f'set(CMAKE_{language}_COMPILER_ID "AppleClang")\nset(CMAKE_{language}_COMPILER_VERSION "17.0.0")\n')
        (self.build / "src/dmg-venv").symlink_to(self.state["inputs"]["packaging_env"], target_is_directory=True)
    def source_identity(self):
        native.require((self.checkout / "HEAD").read_text() == self.state["inputs"]["candidate"], "HEAD changed")
        return {"candidate": self.state["inputs"]["candidate"], "helper": native.file_evidence(self.checkout / "macdylibbundler/dylibbundler")}


@unittest.skipUnless(os.name == "posix", "Native workspace locking/symlinks require POSIX")
class NativeOrchestration(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.workspace = self.base / "release"
        self.workspace.mkdir()
        for name in ("logs", "evidence", "checkpoints", "artifacts", "failed"):
            (self.workspace / name).mkdir()
        packaging = self.base / "packaging"; packaging.mkdir()
        sdk = self.base / "sdk"; sdk.mkdir()
        inputs = {"release_number": 27, "candidate": "a" * 40, "jobs": 2, "source": str(self.base / "source"),
                  "developer_dir": str(self.base / "Xcode"), "sdkroot": str(sdk), "packaging_env": str(packaging)}
        self.state = {"inputs": inputs, "inputs_sha256": native.digest(inputs), "sequence": 0, "stages": {},
                      "fixture_toolchain": {"sdkroot": str(sdk), "C": "/mock/clang", "CXX": "/mock/clang++",
                                            "OBJCXX": "/mock/clang++", "packaging_packages": {"dmgbuild": "installed"},
                                            "commands": {"cmake": {"version": "cmake version 4.0.0"}}}}
        self.release = SandboxRelease(self.workspace, self.state, FakeRunner)
        FakeRunner.calls, FakeRunner.failure, FakeRunner.interrupt = [], None, False
        SandboxRelease.operations = []

    def execute(self, release=None):
        with redirect_stdout(io.StringIO()): (release or self.release).execute(None)

    def test_complete_then_resume_does_not_rebuild_or_repackage(self):
        self.execute()
        first = len(FakeRunner.calls)
        self.execute()
        self.assertEqual(len(FakeRunner.calls), first)
        self.assertEqual(SandboxRelease.operations, ["preflight", "checkout", "configure"])
        self.assertEqual(self.release.verify_completed(), "package")
        self.assertTrue((self.workspace / self.state["build_log"]).is_file())

    def test_failed_build_preserves_log_and_resumes_only_incomplete_stages(self):
        FakeRunner.failure = "build"
        with self.assertRaisesRegex(RuntimeError, "mock command failure"): self.execute()
        first = self.state["stages"]["build"][0]
        self.assertEqual(first["status"], "failed")
        old_log = (self.workspace / first["log"]).read_bytes()
        FakeRunner.failure = None
        restored = SandboxRelease(self.workspace, json.loads((self.workspace / "state.json").read_text()), FakeRunner)
        self.execute(restored)
        self.assertEqual(SandboxRelease.operations, ["preflight", "checkout", "configure"])
        self.assertEqual((self.workspace / first["log"]).read_bytes(), old_log)
        self.assertEqual(len(restored.state["stages"]["build"]), 2)

    def test_interrupted_stage_is_retained(self):
        FakeRunner.failure, FakeRunner.interrupt = "build", True
        with self.assertRaises(KeyboardInterrupt): self.execute()
        self.assertEqual(self.state["stages"]["build"][0]["status"], "interrupted")
        # Also model SIGKILL leaving the last durable attempt marked running.
        self.state["stages"]["build"][0]["status"] = "running"
        FakeRunner.failure = None
        self.execute()
        self.assertEqual(self.state["stages"]["build"][0]["status"], "interrupted")
        self.assertEqual(self.state["stages"]["build"][1]["status"], "complete")

    def test_failed_package_resumes_without_recompiling_and_preserves_partial_dmg(self):
        FakeRunner.failure = "package"
        with self.assertRaises(RuntimeError): self.execute()
        builds = sum(command[:2] == ["cmake", "--build"] and "--target" not in command for command in FakeRunner.calls)
        FakeRunner.failure = None
        self.execute()
        self.assertEqual(sum(command[:2] == ["cmake", "--build"] and "--target" not in command for command in FakeRunner.calls), builds)
        self.assertIn(b"partial failed DMG", [path.read_bytes() for path in (self.workspace / "failed").glob("*.dmg")])
        self.assertEqual(len(self.state["stages"]["package"]), 2)

    def test_configure_retry_keeps_the_expected_packaging_link(self):
        self.execute()
        link = self.release.build / "src/dmg-venv"
        before = os.readlink(link)
        native.Release.configure(self.release)
        self.assertEqual(os.readlink(link), before)

    def test_incompatible_xcode_or_sdk_override_fails_before_packaging(self):
        release = native.Release(self.workspace, self.state, FakeRunner)
        release.runner = FakeRunner(self.workspace / "logs/observe.log", {})
        for xcode, sdk, message in (("Xcode 17.0", "15.5", "Xcode 16.4"), ("Xcode 16.4", "16.0", "SDK 15.5")):
            def command(*args, **kwargs):
                if args[0] == "python3": return "arm64"
                if args[0] == "xcodebuild": return xcode
                if "--show-sdk-path" in args: return self.state["fixture_toolchain"]["sdkroot"]
                if "--show-sdk-version" in args: return sdk
                return ""
            with patch.object(native.platform, "system", return_value="Darwin"), patch.object(native.platform, "machine", return_value="arm64"), patch.object(native.shutil, "which", return_value="/mock/tool"), patch.object(release, "command", side_effect=command):
                with self.assertRaisesRegex(RuntimeError, message): release.observe()

    def test_changed_dmg_is_rejected_without_commands(self):
        self.execute()
        (self.workspace / "artifacts/FreeDV-W2MWS.27-macos.dmg").write_bytes(b"changed")
        count = len(FakeRunner.calls)
        with self.assertRaisesRegex(RuntimeError, "Stale package evidence"): self.execute()
        self.assertEqual(len(FakeRunner.calls), count)

    def test_changed_bundle_or_library_is_stale(self):
        self.execute()
        (self.release.build / "libtest.a").write_bytes(b"changed")
        with self.assertRaisesRegex(RuntimeError, "Stale package evidence"): self.execute()

    def test_checkpoint_configuration_change_rejected(self):
        self.execute()
        self.state["inputs"]["jobs"] = 3
        with self.assertRaisesRegex(RuntimeError, "configuration changed"): self.execute()

    def test_profile_cache_change_rejected(self):
        self.execute()
        cache = self.release.build / "CMakeCache.txt"
        cache.write_text(cache.read_text().replace("ENABLE_LTO:STRING=OFF", "ENABLE_LTO:STRING=ON"))
        with self.assertRaisesRegex(RuntimeError, "Configuration mismatch"): self.execute()

    def test_sdk_omission_rejected(self):
        self.execute()
        flags = self.release.build / "src/CMakeFiles/FreeDV.dir/flags.make"
        flags.write_text(flags.read_text().replace("-isysroot " + self.state["toolchain"]["sdkroot"], ""))
        with self.assertRaisesRegex(RuntimeError, "Missing explicit SDK"): self.execute()

    def test_modified_evidence_file_rejected(self):
        self.execute()
        record = self.state["stages"]["configure"][0]
        (self.workspace / record["evidence"]).write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "checkpoint evidence changed"): self.execute()

    def test_toolchain_change_rejected(self):
        self.execute()
        self.state["fixture_toolchain"]["sdk_version"] = "new"
        with self.assertRaisesRegex(RuntimeError, "Toolchain/prerequisites changed"): self.execute()

    def test_concurrent_lock_refused_and_os_release_allows_resume(self):
        with native.locked(self.workspace):
            with self.assertRaisesRegex(RuntimeError, "busy"):
                with native.locked(self.workspace): self.fail("acquired concurrent lock")
        with native.locked(self.workspace): pass

    def test_atomic_checkpoint_failure_preserves_previous_bytes(self):
        path = self.workspace / "state.json"
        native.atomic_json(path, {"original": True})
        before = path.read_bytes()
        with patch.object(native.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError): native.atomic_json(path, {"original": False})
        self.assertEqual(path.read_bytes(), before)

    def test_existing_workspace_prepare_is_rejected_before_any_command(self):
        with patch.object(native.platform, "system", return_value="Darwin"), patch.object(native.platform, "machine", return_value="arm64"), patch.object(native.subprocess, "check_output") as command:
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                native.main(["prepare", "--release-number", "27", "--workspace", str(self.workspace), "--candidate", "a" * 40,
                             "--source", "unused", "--packaging-env", "unused", "--dylibbundler", "unused", "--validator-dir", "unused",
                             "--automation-revision", "b" * 40, "--windows-run-id", "1", "--linux-run-id", "2"])
            command.assert_not_called()

    def test_missing_prerequisite_blocks_checkout_and_compilation(self):
        release = native.Release(self.workspace, self.state, FakeRunner)
        with patch.object(release, "observe", side_effect=RuntimeError("Missing prerequisite")):
            with self.assertRaisesRegex(RuntimeError, "Missing prerequisite"): self.execute(release)
        self.assertEqual(list(self.state["stages"]), ["preflight"])
        self.assertEqual(FakeRunner.calls, [])

    def test_shared_preflight_generates_references_and_visible_download_progress(self):
        release = native.Release(self.workspace, self.state, FakeRunner)
        release.runner = FakeRunner(self.workspace / "logs/preflight.log", {}, None)
        self.state["inputs"].update(windows_run_id="1", linux_run_id="2")
        refs = {"windows": {"run_id": "1"}, "linux": {"run_id": "2"}}
        def preflight(*args, **kwargs):
            kwargs["download_payload"]({"id": 99, "name": "fixture"}, io.BytesIO())
            return {"ci_artifact_references": refs}
        def command(*args, **kwargs):
            return "cmake_minimum_required(VERSION 3.25)\nset(W2MWS_RELEASE_NUMBER 27)" if "show" in args else "https://github.com/msteele999/freedv-gui.git"
        text = io.StringIO()
        with patch.object(release, "observe", return_value=self.state["fixture_toolchain"]), patch.object(release, "release_record", return_value=None), patch.object(release, "validator"), patch.object(release, "command", side_effect=command), patch.object(release, "tag_identity"), patch.object(native.contract, "preflight", side_effect=preflight), redirect_stdout(text):
            release.preflight()
            release.preflight()  # A failed earlier attempt's records must survive retries.
        self.assertEqual(len(list((self.workspace / "failed").glob("*-ci-preflight.json"))), 1)
        self.assertEqual(json.loads((self.workspace / "ci-references.json").read_text()), refs)
        self.assertIn("Checking artifact 99", text.getvalue())

    def test_package_collision_preserves_canonical_bytes(self):
        self.execute()
        target = self.workspace / "artifacts/FreeDV-W2MWS.27-macos.dmg"
        target.write_bytes(b"preserve collision")
        with redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "collision"): self.release.package()
        self.assertEqual(target.read_bytes(), b"preserve collision")

    def test_environment_uses_explicit_sdk_and_disables_software_resolution(self):
        with patch.dict(os.environ, CFLAGS="-march=native", PIP_FIND_LINKS="untrusted", PYTHONPATH="untrusted"):
            env = self.release.environment("/approved/sdk")
        self.assertEqual(env["SDKROOT"], "/approved/sdk")
        self.assertEqual(env["MACOSX_DEPLOYMENT_TARGET"], "11.0")
        self.assertEqual(env["PIP_NO_INDEX"], "1")
        self.assertNotIn("PIP_FIND_LINKS", env)
        self.assertNotIn("CFLAGS", env)

    def test_runner_captures_both_streams_and_failed_exit_without_real_process(self):
        class Process:
            pid = 99999999
            def __init__(self):
                pipes = []
                for text in (b"stdout record\n", b"stderr record\n"):
                    read, write = os.pipe(); os.write(write, text); os.close(write); pipes.append(os.fdopen(read, "rb"))
                self.stdout, self.stderr = pipes
            def poll(self): return 1
            def wait(self, **kwargs): return 1
        path = self.workspace / "logs/runner.log"
        with patch.object(native.subprocess, "Popen", return_value=Process()) as process, patch.object(native.os, "killpg"), redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "exit 1"):
                native.Runner(path, {}, None).run(["mock-command"])
        self.assertIn(b"stdout record", path.read_bytes())
        self.assertIn(b"stderr record", path.read_bytes())
        self.assertTrue(process.call_args.kwargs["start_new_session"])


    def test_symlinked_default_and_overridden_cpp_invocation_paths_are_preserved(self):
        real = self.base / "clang"; real.write_bytes(b"mock compiler executable")
        alias = self.base / "clang++"; alias.symlink_to(real)
        custom = self.base / "c++"; custom.symlink_to(real)
        helper = self.base / "dylibbundler"; helper.write_bytes(b"helper"); helper.chmod(0o700)
        self.state["inputs"].update(cc=None, cxx=None, objcxx=None, dylibbundler=str(helper))
        release = native.Release(self.workspace, self.state, FakeRunner)
        release.runner = FakeRunner(self.workspace / "logs/compiler-observation.log", {"PATH": "/mock"})
        def command(*args, **kwargs):
            if args[0] == "python3": return "arm64"
            if args[0] == "xcodebuild": return "Xcode 16.4\nBuild version 16F6"
            if "--show-sdk-path" in args: return self.state["fixture_toolchain"]["sdkroot"]
            if "--show-sdk-version" in args: return "15.5"
            if "--find" in args: return str(alias if args[-1] == "clang++" else real)
            if args[0] in (str(real), str(alias), str(custom)): return "Apple clang version 17.0.0"
            if args[0] == "lipo": return "arm64"
            return "tool version"
        with patch.object(native.platform, "system", return_value="Darwin"), patch.object(native.platform, "machine", return_value="arm64"), \
             patch.object(native.shutil, "which", side_effect=lambda name, **_: "/mock/" + name), \
             patch.object(release, "command", side_effect=command), patch.object(release, "packaging", return_value={"prepared": True}):
            for override, expected in ((None, alias), (str(custom), custom)):
                self.state["inputs"].update(cxx=override, objcxx=override)
                observed = release.observe()
                self.assertEqual(observed["CXX"], str(expected))
                self.assertEqual(observed["OBJCXX"], str(expected))
                self.assertEqual(observed["CXX_resolved"], str(real))
                self.assertEqual(observed["CXX_sha256"], native.contract.sha256(real))
                self.state["toolchain"] = observed
                (release.build / "src").mkdir(parents=True, exist_ok=True)
                with patch.object(native, "verify_configuration"):
                    release.configure()
                cmake = next(c for c in reversed(FakeRunner.calls) if c[0] == "cmake")
                self.assertIn("-DCMAKE_CXX_COMPILER=" + str(expected), cmake)
                self.assertIn("-DCMAKE_OBJCXX_COMPILER=" + str(expected), cmake)

    def test_setup_preserves_explicit_compiler_alias_before_observation(self):
        import types
        source = self.base / "source"; source.mkdir()
        executable = self.base / "compiler"; executable.write_text("mock")
        alias = self.base / "c++"; alias.symlink_to(executable)
        validator = self.base / "validator"; validator.mkdir(); (validator / "validate_local_macos.py").write_text("fake")
        values = dict(self.state["inputs"], command="preflight", workspace=str(self.base / "not-created"),
                      source=str(source), dylibbundler=str(executable), cc=str(alias), cxx=str(alias), objcxx=str(alias), historical=True,
                      candidate="a" * 40, automation_revision="b" * 40, validator_dir=str(validator), min_free_gb=20)
        args = types.SimpleNamespace(**values)
        with patch.object(native.platform, "system", return_value="Darwin"), patch.object(native.platform, "machine", return_value="arm64"), \
             patch.object(native, "automation_identity", return_value={"validator_sha256": native.VALIDATOR_SHA256}), \
             patch.object(native.contract, "sha256", return_value=native.VALIDATOR_SHA256):
            inputs = native.setup_inputs(args, Path(values["workspace"]))
        self.assertEqual(inputs["cxx"], str(alias))
        self.assertEqual(inputs["objcxx"], str(alias))

    def test_actual_packaging_observation_is_stable_and_detects_file_changes(self):
        env = Path(self.state["inputs"]["packaging_env"]); (env / "bin").mkdir()
        for name in ("activate", "python3", "pip3", "dmgbuild"):
            path = env / "bin" / name; path.write_text("prepared fixture"); path.chmod(0o700)
        release = native.Release(self.workspace, self.state, FakeRunner)
        def command(*args, **kwargs):
            if "-c" in args: return json.dumps(["arm64", str(env), "/base-python"])
            if "freeze" in args: return "dmgbuild==2.0.0"
            return "prepared fixture output"
        with patch.object(release, "command", side_effect=command):
            before = release.packaging()
            self.assertEqual(before, release.packaging())
            (env / "bin/dmgbuild").write_text("unexpected replacement")
            self.assertNotEqual(before, release.packaging())

    def test_packaging_stage_detects_environment_mutation(self):
        self.execute()
        env = Path(self.state["inputs"]["packaging_env"]); (env / "bin").mkdir()
        for name in ("activate", "python3", "pip3", "dmgbuild"):
            path = env / "bin" / name; path.write_text("fixture"); path.chmod(0o700)
        release = native.Release(self.workspace, self.state, FakeRunner)
        release.runner = FakeRunner(self.workspace / "logs/env-package.log", {})
        def command(*args, **kwargs):
            if "-c" in args: return json.dumps(["arm64", str(env), "/base-python"])
            if "freeze" in args: return "dmgbuild==2.0.0"
            return ""
        original = release.runner.run
        def mutate(args, **kwargs):
            value = original(args, **kwargs)
            if "release" in args: (env / "bin/dmgbuild").write_text("changed during packaging")
            return value
        with patch.object(release, "command", side_effect=command):
            self.state["toolchain"]["packaging_packages"] = release.packaging()
            with patch.object(release.runner, "run", side_effect=mutate), redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(RuntimeError, "Packaging packages changed"): release.package()

    def test_published_targets_fail_production_preflight_but_historical_inspection_is_explicit(self):
        release = native.Release(self.workspace, self.state, FakeRunner)
        self.state["inputs"].update(windows_run_id="1", linux_run_id="2")
        published = {"id": 44, "draft": False, "prerelease": False, "tag_name": release.tag}
        def command(*args, **kwargs):
            if "show" in args: return "cmake_minimum_required(VERSION 3.25)\nset(W2MWS_RELEASE_NUMBER 27)"
            return "https://github.com/msteele999/freedv-gui.git"
        with patch.object(release, "observe", return_value=self.state["fixture_toolchain"]), patch.object(release, "validator"), \
             patch.object(release, "tag_identity"), patch.object(release, "release_record", return_value=published), \
             patch.object(release, "command", side_effect=command), patch.object(native.contract, "preflight", return_value={"ci_artifact_references": {}}) as ci, \
             patch.object(native.contract, "historical_metadata", return_value={"status": "passed"}) as metadata:
            with self.assertRaisesRegex(RuntimeError, "Published"): release.inspect_preflight()
            ci.assert_not_called()
            report = release.inspect_preflight(historical=True)
            metadata.assert_called_once()
            ci.assert_not_called()
        self.assertFalse(report["release_eligibility"]["production_eligible"])
        self.assertTrue(report["release_eligibility"]["published"])
        self.assertFalse(release.checkout.exists())

    def test_standalone_preflight_cli_never_creates_workspace_or_builds(self):
        prospective = self.base / "inspection-only"
        arguments = ["preflight", "--historical", "--release-number", "27", "--workspace", str(prospective),
                     "--candidate", "a" * 40, "--source", "unused", "--packaging-env", "unused", "--dylibbundler", "unused",
                     "--validator-dir", "unused", "--automation-revision", "b" * 40, "--windows-run-id", "1", "--linux-run-id", "2"]
        with patch.object(native, "setup_inputs", return_value=self.state["inputs"]), \
             patch.object(native.Release, "inspect_preflight", return_value={"status": "passed", "release_eligibility": {"production_eligible": False}}) as inspect, \
             patch.object(native, "inspection_log", return_value=self.base / "inspection.log"), \
             patch.object(native.Release, "execute", side_effect=AssertionError("must not build")), \
             patch.object(native.Release, "save", side_effect=AssertionError("must not checkpoint")), redirect_stdout(io.StringIO()):
            native.main(arguments)
        inspect.assert_called_once_with(True)
        self.assertFalse(prospective.exists())


    def test_new_resolved_metadata_does_not_force_rebuild_of_a_valid_old_checkpoint(self):
        old = {"CXX": "/usr/bin/c++", "CXX_sha256": "a" * 64, "sdkroot": "/approved/sdk"}
        observed = dict(old, CXX_resolved="/approved/toolchain/clang")
        frozen = dict(old)
        self.assertTrue(native.compatible_toolchain(old, observed))
        self.assertEqual(old, frozen)
        for changed in (dict(observed, CXX="/approved/toolchain/clang"), dict(observed, CXX_sha256="b" * 64),
                        dict(observed, sdkroot="/other/sdk"), dict(observed, unreviewed_setting=True)):
            self.assertFalse(native.compatible_toolchain(old, changed))


    def test_get_transient_retry_and_clean_download_restart(self):
        runner = native.Runner(self.workspace / "logs/network.log", {})
        attempt = []
        with tempfile.TemporaryFile() as output:
            def transfer(args, **kwargs):
                attempt.append(kwargs["timeout"])
                self.assertEqual(output.tell(), 0)
                self.assertEqual(output.read(), b""); output.seek(0)
                output.write(b"partial" if len(attempt) == 1 else b"complete")
                output.flush()
                if len(attempt) == 1: raise native.github_failure("read: connection reset by peer")
                return ""
            with patch.object(runner, "_run_once", side_effect=transfer), patch.object(native.time, "sleep") as sleep, redirect_stdout(io.StringIO()):
                runner.run(["gh", "api", "repos/example/artifact/zip"], output=output)
            output.seek(0); self.assertEqual(output.read(), b"complete")
        self.assertEqual(len(attempt), 2)
        self.assertTrue(all(0 < value <= 120 for value in attempt))
        sleep.assert_called_once_with(2)

    def test_get_retry_exhaustion_is_bounded_and_concise(self):
        runner = native.Runner(self.workspace / "logs/network.log", {})
        with patch.object(runner, "_run_once", side_effect=native.github_failure("gh: request failed (HTTP 503)")) as command, \
             patch.object(native.time, "sleep") as sleep, redirect_stdout(io.StringIO()) as console:
            with self.assertRaisesRegex(RuntimeError, "after 3 attempt"):
                runner.run(["gh", "api", "repos/example/jobs"])
        self.assertEqual(command.call_count, 3)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [2, 5])
        self.assertTrue(all(0 < c.kwargs["timeout"] <= 45 for c in command.call_args_list))
        self.assertLess(len(console.getvalue()), 1500)
        self.assertIn("attempt 3 failed", runner.log.read_text())

    def test_nonretryable_errors_and_write_commands_never_retry(self):
        runner = native.Runner(self.workspace / "logs/network.log", {})
        for text in ("gh: HTTP 401", "gh: HTTP 403", "gh: HTTP 404", "gh: HTTP 422", "unknown local error"):
            with patch.object(runner, "_run_once", side_effect=native.github_failure(text)) as command:
                with redirect_stdout(io.StringIO()), self.assertRaises(RuntimeError): runner.run(["gh", "api", "repos/example/jobs"])
            self.assertEqual(command.call_count, 1)
        for args in (["gh", "api", "-X", "POST", "dispatches"], ["gh", "api", "--method=PATCH", "releases/1"],
                     ["gh", "api", "endpoint", "-f", "body=value"], ["gh", "api", "endpoint", "--input", "payload.json"],
                     ["gh", "release", "upload", "tag", "file"], ["gh", "release", "create", "tag"], ["cmake", "--build", "fixture"]):
            with patch.object(runner, "_run_once", side_effect=native.GitHubReadFailure("connection reset", True)) as command:
                with self.assertRaises(RuntimeError): runner.run(args)
            command.assert_called_once()
            self.assertNotIn("timeout", command.call_args.kwargs)

    def test_deterministic_payload_validation_failure_never_retries(self):
        runner = native.Runner(self.workspace / "logs/network.log", {})
        with patch.object(runner, "_run_once", side_effect=RuntimeError("SHA256 mismatch")) as command:
            with redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, "SHA256"):
                runner.run(["gh", "api", "artifact"])
        command.assert_called_once()

    def test_total_get_deadline_stops_retries(self):
        runner = native.Runner(self.workspace / "logs/network.log", {})
        with patch.object(native.time, "monotonic", side_effect=[0, 0, 149]), \
             patch.object(runner, "_run_once", side_effect=native.GitHubReadFailure("timeout", True)) as command, \
             patch.object(native.time, "sleep") as sleep, redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, "deadline exceeded"):
                runner.run(["gh", "api", "metadata"])
        command.assert_called_once(); sleep.assert_not_called()

    def test_failed_inspection_keeps_diagnostics_without_dumping_api_responses(self):
        log = self.base / "durable-inspection.log"
        arguments = ["preflight", "--historical", "--release-number", "27", "--workspace", str(self.base / "inspection"),
                     "--candidate", "a" * 40, "--source", "unused", "--packaging-env", "unused", "--dylibbundler", "unused",
                     "--validator-dir", "unused", "--automation-revision", "b" * 40, "--windows-run-id", "1", "--linux-run-id", "2"]
        def failed(*_):
            log.write_text('RAW_API_RESPONSE:' + 'x' * 100000)
            raise RuntimeError("GET jobs failed after 3 attempts: connection reset")
        from contextlib import redirect_stderr
        with patch.object(native, "inspection_log", return_value=log), patch.object(native, "setup_inputs", return_value=self.state["inputs"]), \
             patch.object(native.Release, "inspect_preflight", side_effect=failed), redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(RuntimeError): native.main(arguments)
        self.assertTrue(log.exists()); self.assertIn("RAW_API_RESPONSE", log.read_text())
        self.assertNotIn("RAW_API_RESPONSE", out.getvalue()+err.getvalue())
        self.assertLess(len(out.getvalue()+err.getvalue()), 1500)
        self.assertIn(str(log), err.getvalue())

    def test_inspection_log_is_unique_and_retained_outside_workspace(self):
        with patch.object(native.Path, "home", return_value=self.base):
            first = native.inspection_log(); second = native.inspection_log()
        self.assertNotEqual(first, second)
        self.assertTrue(first.is_file() and second.is_file())
        self.assertFalse(first.is_relative_to(self.workspace))
        self.assertEqual(first.stat().st_mode & 0o777, 0o600)


    def test_get_process_deadline_terminates_the_command(self):
        import types
        class Process:
            pid = 99999999
            stdout = io.BytesIO()
            stderr = io.BytesIO()
            def poll(self): return None
            def wait(self, **kwargs): return 0
        from unittest.mock import MagicMock
        selector = MagicMock(); selector.get_map.return_value = {"open": True}; selector.select.return_value = []
        runner = native.Runner(self.workspace / "logs/deadline.log", {})
        with patch.object(native.subprocess, "Popen", return_value=Process()), \
             patch.object(native.selectors, "DefaultSelector", return_value=selector), \
             patch.object(native.time, "monotonic", side_effect=[0, 1]), patch.object(native.os, "killpg") as terminate, redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(native.GitHubReadFailure, "deadline exceeded"):
                runner._run_once(["gh", "api", "metadata"], timeout=0.1)
        terminate.assert_called_once_with(99999999, native.signal.SIGTERM)


class ReleaseProfileAutomation(unittest.TestCase):
    def test_approved_profile_checksums_and_automation_source_binding(self):
        revision = "a"*40
        source = Path(native.__file__).read_bytes()
        workflow = (ROOT / ".github/workflows/w2mws-release.yml").read_bytes()
        def response(args):
            return workflow if args[-1].endswith("w2mws-release.yml") else source
        with patch.object(native.contract, "trusted_local_contract", return_value={"automation_revision":revision}), \
             patch.object(native.subprocess,"check_output",side_effect=response):
            self.assertEqual(native.automation_identity(revision,26)["validator_sha256"],native.VALIDATOR_SHA256)
            self.assertEqual(native.automation_identity(revision,27)["validator_sha256"],native.VALIDATOR_V5_SHA256)
            self.assertEqual(native.automation_identity(revision,28)["validator_sha256"],native.VALIDATOR_V6_SHA256)
            workflow = workflow.replace(native.VALIDATOR_V5_SHA256.encode(),b"0"*64)
            with self.assertRaises(RuntimeError): native.automation_identity(revision,27)
            source = b"unreviewed orchestrator"
            with self.assertRaises(RuntimeError): native.automation_identity(revision,26)
        for number in (25,0,"27"):
            with self.assertRaises(RuntimeError): native.validator_contract(number)


if __name__ == "__main__": unittest.main()
