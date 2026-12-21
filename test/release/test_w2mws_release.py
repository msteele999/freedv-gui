"""Release infrastructure only: no applications, installers, network or uploads.

Run with python3 -B test/release/test_w2mws_release.py. Optional read-only replay:
W2MWS_RELEASE_EVIDENCE_DIR points to retained *-run.json, *-jobs.json,
*-artifacts.json and stable26-local-validation.json records from GitHub.
"""
import ast
import base64
import copy
import json
import importlib.util
import os
from pathlib import Path
import types
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
CANDIDATE = "53310c0c70c17495fe2f519e0525083051bb5668"


def assembler():
    # Load definitions from the actual workflow; never execute its assembly body.
    source = (REPO / ".github/workflows/w2mws-release.yml").read_text()
    source = source.split("        run: |\n", 1)[1]
    source = "\n".join(line[10:] if line.startswith("          ") else line
                       for line in source.splitlines()) + "\n"
    tree = ast.parse(source)
    definitions = [node for node in tree.body
                   if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
    namespace = {}
    exec(compile(ast.Module(body=definitions, type_ignores=[]), "assembler-definitions", "exec"), namespace)
    namespace.update(REPO="msteele999/freedv-gui", TAG="v3.0-dev-W2MWS.26",
                     CANDIDATE=CANDIDATE, LOCAL_MACOS=True, verification={})
    constants = {"LOCAL_VALIDATOR_SHA256", "ARCHES", "MACOS_FALLBACK", "safe_version",
                 "patterns", "required_slots", "release_version", "extensions", "release_names"}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in constants
                                               for t in node.targets):
            exec(compile(ast.Module(body=[node], type_ignores=[]), "assembler-constants", "exec"), namespace)
    spec = importlib.util.spec_from_file_location("release_verification", REPO / "scripts/release/verification.py")
    contract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contract)
    namespace["contract"] = contract
    return namespace


def job(name, steps):
    return {"id": name, "name": name, "status": "completed", "conclusion": "success",
            "run_attempt": 1, "steps": [{"name": n, "status": "completed", "conclusion": c}
                                        for n, c in steps.items()]}


def linux_jobs():
    jobs = []
    for os_name in ("ubuntu-22.04", "ubuntu-24.04", "ubuntu-26.04",
                    "ubuntu-22.04-arm", "ubuntu-24.04-arm", "ubuntu-26.04-arm"):
        for audio in (0, 1):
            jobs.append(job(f"test-application ({os_name}, WITH_ASAN=0, USE_NATIVE_AUDIO={audio})", {
                "Execute unit tests": "success" if audio else "skipped",
                "Execute GUI tests": "success" if audio and os_name == "ubuntu-26.04" else "skipped"}))
        for mode in ("RADEV1", "RADEV2"):
            jobs.append(job(f"test-appimage-ubuntu ({mode}, {os_name})", {"Sanity check RADE": "success"}))
    for os_name in ("ubuntu-26.04", "ubuntu-26.04-arm"):
        for san in ("WITH_ASAN=1", "WITH_UBSAN=1", "WITH_TSAN=1", "WITH_RTSAN=1"):
            jobs.append(job(f"test-application ({os_name}, {san}, USE_NATIVE_AUDIO=1)", {
                "Execute unit tests": "success",
                "Execute GUI tests": "success" if os_name == "ubuntu-26.04" else "skipped"}))
    for fedora in (42, 43):
        for mode in ("RADEV1", "RADEV2"):
            jobs.append(job(f"test-appimage-fedora ({mode}, ubuntu-26.04, {fedora})",
                            {"Sanity check RADE": "success"}))
    return jobs + [job("coverage", {"Execute unit and GUI tests": "success"}), job("lint", {})]


def windows_jobs():
    jobs = []
    audio = {"Test RADE": "success", "Test RADE Loss": "success", "Test RADE Reporting": "success"}
    for prefix in ("test", "test-radev2"):
        for arch in ("x86_64", "aarch64"):
            jobs.append(job(f"{prefix} / test (runner, {arch})", audio))
    for prefix in ("test-sanitizer", "test-radev2-sanitizer"):
        for san, arch in (("UBSAN", "x86_64"), ("UBSAN", "aarch64"), ("ASAN", "x86_64")):
            jobs.append(job(f"{prefix} / test ({san}, {arch}, runner)",
                            dict(audio, **{"Check for sanitizer errors": "success"})))
    for variant, arch in (("plain", "x86_64"), ("plain", "aarch64"), ("UBSAN", "x86_64"),
                          ("UBSAN", "aarch64"), ("ASAN", "x86_64")):
        jobs.append(job(f"unit-tests ({variant}, {arch})", {f"Run unit tests ({variant})": "success"}))
    return jobs + [job("gui-tests", {"Run GUI tests": "success"})]


class VerificationMatrix(unittest.TestCase):
    def setUp(self):
        self.validate = assembler()["validate_dual_mode_jobs"]

    def test_actual_linux_gui_scope(self):
        jobs = linux_jobs()
        self.assertEqual(len(self.validate("linux", jobs)), 38)
        self.assertEqual(sum(s["conclusion"] == "success" for j in jobs
                             for s in j["steps"] if s["name"] == "Execute GUI tests"), 5)

    def test_windows_full_matrix(self):
        self.assertEqual(len(self.validate("windows", windows_jobs())), 16)

    def test_every_applicable_step_is_required(self):
        for platform, factory in (("linux", linux_jobs), ("windows", windows_jobs)):
            original = factory()
            for index, record in enumerate(original):
                for step_index, step in enumerate(record["steps"]):
                    if step["conclusion"] != "success":
                        continue  # Deliberate matrix skips are tested above.
                    for conclusion in ("skipped", "failure"):
                        with self.subTest(platform=platform, job=record["name"], step=step["name"], conclusion=conclusion):
                            changed = copy.deepcopy(original)
                            changed[index]["steps"][step_index]["conclusion"] = conclusion
                            with self.assertRaisesRegex(RuntimeError, "Required verification step"):
                                self.validate(platform, changed)

    def test_missing_or_unsuccessful_required_jobs_rejected(self):
        for platform, factory in (("linux", linux_jobs), ("windows", windows_jobs)):
            original = factory()
            for index, record in enumerate(original):
                with self.subTest(platform=platform, job=record["name"]):
                    with self.assertRaisesRegex(RuntimeError, "Missing/ambiguous"):
                        self.validate(platform, original[:index] + original[index + 1:])
                    changed = copy.deepcopy(original)
                    changed[index]["conclusion"] = "skipped"
                    with self.assertRaisesRegex(RuntimeError, "Required verification failed/skipped"):
                        self.validate(platform, changed)

    def test_duplicate_jobs_rejected(self):
        for platform, factory in (("linux", linux_jobs), ("windows", windows_jobs)):
            jobs = factory()
            with self.assertRaisesRegex(RuntimeError, "Missing/ambiguous"):
                self.validate(platform, jobs + [copy.deepcopy(jobs[0])])

    def test_preserve_individual_job_attempt(self):
        jobs = windows_jobs()
        jobs[0]["run_attempt"] = 2
        self.assertEqual(self.validate("windows", jobs)[0]["run_attempt"], 2)


class NativeIdentity(unittest.TestCase):
    def setUp(self):
        self.ns = assembler()
        self.spec = {"tag": self.ns["TAG"], "build_commit": CANDIDATE, "release_commit": CANDIDATE}
        self.manifest = {"schema": "freedv-local-macos-validation", "schema_version": 4,
                         "status": "passed", "provenance_kind": "local",
                         "validator": {"sha256": self.ns["LOCAL_VALIDATOR_SHA256"][4]},
                         "expected_build_commit": CANDIDATE, "expected_release_commit": CANDIDATE,
                         "release_tag": self.ns["TAG"]}

    def test_v4_identity_accepted(self):
        self.ns["validate_manifest_identity"](self.manifest, self.spec)

    def test_incompatible_contract_or_identity_rejected(self):
        for key, value in (("schema_version", 3), ("status", "failed"), ("provenance_kind", "ci"),
                           ("expected_build_commit", "b" * 40), ("expected_release_commit", "b" * 40),
                           ("release_tag", "v3.0-dev-W2MWS.27"), ("validator", {"sha256": "0" * 64})):
            with self.subTest(field=key):
                changed = dict(self.manifest, **{key: value})
                with self.assertRaises(RuntimeError):
                    self.ns["validate_manifest_identity"](changed, self.spec)


@unittest.skipUnless(os.environ.get("W2MWS_RELEASE_EVIDENCE_DIR"), "Optional retained GitHub evidence not supplied")
class RetainedEvidence(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["W2MWS_RELEASE_EVIDENCE_DIR"])
        self.ns = assembler()

    def test_successful_ci_runs_and_artifact_metadata(self):
        for platform, run_id in (("windows", "50558188865"), ("linux", "50558188833")):
            run = json.loads((self.root / f"{platform}-run.json").read_text())
            jobs = json.loads((self.root / f"{platform}-jobs.json").read_text())
            with patch.dict(self.ns, api=lambda _: run if _ == f"actions/runs/{run_id}" else {"id": run["workflow_id"]},
                            list_all=lambda *_: jobs):
                self.assertEqual(self.ns["validate_run"](platform, run_id, f"cmake-{platform}.yml"), run)
            artifacts = json.loads((self.root / f"{platform}-artifacts.json").read_text())["artifacts"]
            selected = [a for a in artifacts if self.ns["production_slot"](platform, a["name"]) or
                        a["name"] in ("reference-RADEV1", "reference-RADEV2")]
            self.assertEqual(len(selected), 4)
            for artifact in selected:
                self.ns["validate_artifact"](artifact, run)

    def test_complete_staged_native_manifest_contract(self):
        path = self.root / "stable26-local-validation.json"
        manifest = json.loads(path.read_text())
        spec = {"tag": self.ns["TAG"], "build_commit": CANDIDATE, "release_commit": CANDIDATE,
                "application_version": "3.0.0-dev-W2MWS.26", "dmg": "FreeDV-W2MWS.26-macos.dmg",
                "sha256": manifest["dmg"]["sha256"], "ci_artifact_references": {}}
        for platform in ("windows", "linux"):
            run = json.loads((self.root / f"{platform}-run.json").read_text())
            artifacts = json.loads((self.root / f"{platform}-artifacts.json").read_text())["artifacts"]
            selected = {self.ns["production_slot"](platform, a["name"]): a for a in artifacts
                        if self.ns["production_slot"](platform, a["name"])}
            spec["ci_artifact_references"][platform] = {
                "run_id": str(run["id"]),
                "x86_64_artifact_id": str(selected[platform + "-x86_64"]["id"]),
                "arm64_artifact_id": str(selected[platform + "-arm64"]["id"])}

        def source_api(request):
            prefix, ref = request.split("?ref=")
            self.assertEqual(ref, CANDIDATE)
            name = prefix.removeprefix("contents/")
            self.assertIn(name, ("CMakeLists.txt", "cmake/wxWidgets-Direct2D-color-font.patch"))
            return {"encoding": "base64", "content": base64.b64encode((REPO / name).read_bytes()).decode()}

        # This checks manifest compatibility only. No DMG is downloaded, created,
        # mounted, executed or claimed verified by this test.
        dmg = types.SimpleNamespace(name=spec["dmg"], stat=lambda: types.SimpleNamespace(st_size=manifest["dmg"]["size"]))
        with patch.dict(self.ns, api=source_api, sha256=lambda _: spec["sha256"], validate_installer=lambda *_: None):
            self.ns["validate_local_manifest"](spec, path, dmg)


if __name__ == "__main__":
    unittest.main()
