"""Policy equivalence, trust-boundary and offline preflight regression tests."""
import ast
import base64
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import textwrap
import types
import unittest
from unittest.mock import patch
import zipfile

from test_w2mws_release import REPO, CANDIDATE, assembler, linux_jobs, windows_jobs


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


POLICY_PATH = REPO / "scripts/release/verification.py"
ORIGINAL_PATH = REPO / "test/release/fixtures/original_verification.py"


def reference(mode):
    return {"mode": mode, "source_commit": CANDIDATE,
            "rade_c_commit": "28d4483acf7e4926a198b55d4efe1727d1b8dec5",
            "radae_commit": "b9abf772ea1ba5c7763904d3492520ac45770420",
            "opus_archive": "https://downloads.xiph.org/releases/opus/opus-1.6.1.tar.gz",
            "opus_archive_hash": "SHA256=6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1",
            "corpus_sha256": "88cad4597e0b3be99d70ffd216e4f0c0b83fe353017dad369893068260f1fc5a",
            "reference_flags": ["--v2"] if mode == "RADEV2" else [],
            "input": "16000 Hz mono signed 16-bit PCM", "clip_start": 100, "clip_end": 300, "baseline": 0.113}


class Evidence:
    def __init__(self):
        self.runs, self.jobs, self.artifacts, self.bytes = {}, {}, {}, {}
        for index, (platform, factory) in enumerate((("windows", windows_jobs), ("linux", linux_jobs)), 1):
            run_id = str(index * 100)
            self.runs[platform] = {"id": int(run_id), "repository": {"id": 900, "full_name": "msteele999/freedv-gui"},
                "head_repository": {"full_name": "msteele999/freedv-gui"}, "head_sha": CANDIDATE,
                "path": f".github/workflows/cmake-{platform}.yml", "workflow_id": index,
                "status": "completed", "conclusion": "success", "run_attempt": 2}
            self.jobs[run_id] = factory()
            self.artifacts[run_id] = []
            for arch in ("x86_64", "aarch64"):
                if platform == "windows":
                    name = f"FreeDV-test-windows-{arch}.exe"
                    payload = bytearray(128)
                    payload[:2] = b"MZ"
                    struct.pack_into("<I", payload, 60, 64)
                    payload[64:68] = b"PE\0\0"
                else:
                    name = f"FreeDV-W2MWS-test-{arch}.AppImage"
                    payload = bytearray(64)
                    payload[:6] = b"\x7fELF\x02\x01"
                    payload[8:11] = b"AI\x02"
                    struct.pack_into("<H", payload, 18, 62 if arch == "x86_64" else 183)
                self.add(run_id, name, bytes(payload))
            for mode in ("RADEV1", "RADEV2"):
                self.add(run_id, "reference-" + mode, json.dumps(reference(mode)).encode())

    def add(self, run_id, name, payload):
        artifact_id = len(self.bytes) + 1000
        self.bytes[artifact_id] = payload
        run = next(r for r in self.runs.values() if str(r["id"]) == run_id)
        artifact = {"id": artifact_id, "name": name, "expired": False, "expires_at": "2099-01-01T00:00:00Z",
                    "size_in_bytes": len(payload), "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
                    "workflow_run": {"id": run["id"], "repository_id": 900, "head_repository_id": 900,
                                     "head_sha": CANDIDATE}}
        self.artifacts[run_id].append(artifact)
        return artifact

    def api(self, path):
        if path.startswith("actions/workflows/"):
            return {"id": 1 if path.endswith("cmake-windows.yml") else 2}
        if path.startswith("actions/artifacts/"):
            return next(a for values in self.artifacts.values() for a in values if a["id"] == int(path.rsplit("/", 1)[1]))
        return next(r for r in self.runs.values() if str(r["id"]) == path.rsplit("/", 1)[1])

    def list_all(self, path, key):
        run_id = path.split("/")[2]
        return self.jobs[run_id] if key == "jobs" else self.artifacts[run_id]

    def download(self, artifact, stream):
        stream.write(self.bytes[artifact["id"]])


class Equivalence(unittest.TestCase):
    def setUp(self):
        self.old, self.new = load(ORIGINAL_PATH), load(POLICY_PATH)
        self.old.CANDIDATE = CANDIDATE
        self.old.verification = {}

    def same_result(self, old, new):
        def outcome(fn):
            try:
                return (True, fn())
            except (RuntimeError, KeyError, TypeError, ValueError, ArithmeticError) as error:
                return (False, type(error).__name__, str(error))
        before, after = outcome(old), outcome(new)
        self.assertEqual(before, after)
        return after

    # validate_reference now has explicit profiles; frozen historical semantic
    # acceptance/rejection replay below remains authoritative for its old branch.
    def test_original_function_bodies_preserved(self):
        trees = [ast.parse(path.read_text()) for path in (ORIGINAL_PATH, POLICY_PATH)]
        for name in ("same_source", "validate_dual_mode_jobs", "validate_artifact", "sha256", "check_hash",
                     "validate_installer", "require_inventory", "production_slot"):
            definitions = [next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name) for tree in trees]
            self.assertEqual(ast.dump(definitions[0]), ast.dump(definitions[1]), name)

    def test_original_collect_production_path_preserved(self):
        before = next(n for n in ast.parse(ORIGINAL_PATH.read_text()).body
                      if isinstance(n, ast.FunctionDef) and n.name == "collect")
        after = next(n for n in ast.parse(POLICY_PATH.read_text()).body
                     if isinstance(n, ast.FunctionDef) and n.name == "collect")
        after.args.kwonlyargs = []
        after.args.kw_defaults = []
        class ProductionDownload(ast.NodeTransformer):
            def visit_If(self, node):
                if ast.unparse(node.test) == "download_payload is None":
                    return node.body
                return self.generic_visit(node)
        after = ProductionDownload().visit(after)
        self.assertEqual(ast.dump(before), ast.dump(after))

    def test_all_job_and_step_failures_match_original(self):
        for platform, factory in (("windows", windows_jobs), ("linux", linux_jobs)):
            original = factory()
            self.assertTrue(self.same_result(lambda: self.old.validate_dual_mode_jobs(platform, original),
                                            lambda: self.new.validate_dual_mode_jobs(platform, original))[0])
            cases = [original + [copy.deepcopy(original[0])]]
            for index, job in enumerate(original):
                cases.append(original[:index] + original[index + 1:])
                for state in ("failure", "skipped"):
                    jobs = copy.deepcopy(original)
                    jobs[index]["conclusion"] = state
                    cases.append(jobs)
                for step_index, step in enumerate(job["steps"]):
                    if step["conclusion"] != "success":
                        continue
                    jobs = copy.deepcopy(original)
                    del jobs[index]["steps"][step_index]
                    cases.append(jobs)
                    for state in ("failure", "skipped"):
                        jobs = copy.deepcopy(original)
                        jobs[index]["steps"][step_index]["conclusion"] = state
                        cases.append(jobs)
            for index, jobs in enumerate(cases):
                with self.subTest(platform=platform, mutation=index):
                    self.assertFalse(self.same_result(lambda: self.old.validate_dual_mode_jobs(platform, jobs),
                                                     lambda: self.new.validate_dual_mode_jobs(platform, jobs))[0])

    def test_mac_ci_branches_preserved(self):
        ns = assembler()
        for producer in ("cmake-macos.yml", "cmake-macos-intel-fallback.yml"):
            run = dict(Evidence().runs["windows"], path=".github/workflows/" + producer, event="workflow_dispatch")
            if producer == "cmake-macos.yml":
                jobs = [{"name": "dist-pgo-build", "status": "completed", "conclusion": "success"}]
            else:
                jobs = [{"name": "build-universal", "status": "completed", "conclusion": "success", "labels": ["macos-15"],
                         "steps": [{"name": name, "status": "completed", "conclusion": "success"} for name in
                                   ("Validate application and packaged DMG", "Ensure validation image is detached",
                                    "Stash validated disk image", "Stash validation manifest")]}]
            api = lambda path: run if path.startswith("actions/runs/") else {"id": run["workflow_id"]}
            self.old.api, self.old.list_all = api, lambda *_: jobs
            self.old.MACOS_FALLBACK, self.old.fallback_host = ns["MACOS_FALLBACK"], ns["fallback_host"]
            with patch.dict(ns, api=api, list_all=lambda *_: jobs):
                self.assertTrue(self.same_result(lambda: self.old.validate_run("macos", "100", producer),
                                                lambda: ns["validate_run"]("macos", "100", producer))[0])

    def test_duplicate_successful_step_keeps_original_semantics(self):
        jobs = windows_jobs()
        jobs[0]["steps"].append(copy.deepcopy(jobs[0]["steps"][0]))
        self.assertTrue(self.same_result(lambda: self.old.validate_dual_mode_jobs("windows", jobs),
                                        lambda: self.new.validate_dual_mode_jobs("windows", jobs))[0])

    def test_retry_contract_identity_is_assembler_only(self):
        ns = assembler()
        before = {"candidate_commit": CANDIDATE, "assembler": {"workflow_sha": "a" * 40}}
        after = {"candidate_commit": CANDIDATE, "assembler": {"workflow_sha": "b" * 40,
                 "verification_contract": {"automation_revision": "b" * 40, "sha256": "1" * 64}}}
        self.assertEqual(ns["compare_assembly_inputs"](before, after), (before["assembler"], after["assembler"]))

    def test_run_identity_rejections_match_original(self):
        for platform in ("windows", "linux"):
            for field, value in ((None, None), ("head_sha", "b" * 40), ("status", "in_progress"),
                                 ("conclusion", "failure"), ("workflow_id", 999), ("path", "wrong.yml"),
                                 ("repository", {"id": 900, "full_name": "other/repo"}),
                                 ("head_repository", {"full_name": "other/repo"})):
                e = Evidence()
                if field:
                    e.runs[platform][field] = value
                self.old.api, self.old.list_all = e.api, e.list_all
                run_id = str(e.runs[platform]["id"])
                def before():
                    result = self.old.validate_run(platform, run_id, f"cmake-{platform}.yml")
                    return result, self.old.verification[platform]
                after = lambda: self.new.validate_ci_run(platform, run_id, f"cmake-{platform}.yml", CANDIDATE, e.api, e.list_all)
                self.assertEqual(self.same_result(before, after)[0], field is None)

    def test_architecture_and_mode_jobs_cannot_be_substituted(self):
        for platform, factory in (("windows", windows_jobs), ("linux", linux_jobs)):
            for old, new in (("aarch64", "x86_64"), ("RADEV2", "RADEV1"), ("test-radev2", "test"),
                             ("ubuntu-26.04-arm", "ubuntu-26.04")):
                jobs = factory()
                for job in jobs:
                    job["name"] = job["name"].replace(old, new)
                if jobs != factory():
                    self.assertFalse(self.same_result(lambda: self.old.validate_dual_mode_jobs(platform, jobs),
                                                     lambda: self.new.validate_dual_mode_jobs(platform, jobs))[0])

    def test_artifact_metadata_rejections_match(self):
        e = Evidence()
        original = e.artifacts["100"][0]
        mutations = ({}, {"expired": True}, {"digest": "bad"}, {"expires_at": "2000-01-01T00:00:00Z"},
                     {"size_in_bytes": 0}, {"workflow_run": dict(original["workflow_run"], head_sha="b" * 40)})
        for mutation in mutations:
            artifact = dict(original, **mutation)
            self.assertEqual(self.same_result(lambda: self.old.validate_artifact(artifact, e.runs["windows"]),
                                             lambda: self.new.validate_artifact(artifact, e.runs["windows"]))[0], not mutation)
        for field in original:
            artifact = dict(original)
            del artifact[field]
            # The original policy does not read every field in this helper.
            self.same_result(lambda: self.old.validate_artifact(artifact, e.runs["windows"]),
                             lambda: self.new.validate_artifact(artifact, e.runs["windows"]))

    def test_missing_duplicate_references_and_changed_declarations(self):
        e = Evidence()
        for mode in ("RADEV1", "RADEV2"):
            artifacts = e.artifacts["100"]
            reference_artifact = next(a for a in artifacts if a["name"] == "reference-" + mode)
            for values in (artifacts, [a for a in artifacts if a != reference_artifact], artifacts + [reference_artifact]):
                self.same_result(lambda: self.old.reference_artifact(values, mode),
                                 lambda: self.new.reference_artifact(values, mode))
            value = reference(mode)
            self.assertTrue(self.same_result(lambda: self.old.validate_reference(value, mode, CANDIDATE),
                                            lambda: self.new.validate_reference(value, mode, CANDIDATE))[0])
            for key in value:
                for mutation in ("missing", "invalid"):
                    value = reference(mode)
                    if mutation == "missing": del value[key]
                    else: value[key] = "invalid"
                    self.assertFalse(self.same_result(lambda: self.old.validate_reference(value, mode, CANDIDATE),
                                                     lambda: self.new.validate_reference(value, mode, CANDIDATE))[0])

    def test_original_collect_digest_archive_and_installer_checks(self):
        for case in ("raw", "zip", "bad-digest", "bad-header", "traversal", "symlink", "collision"):
            results = []
            for module in (self.old, self.new):
                e = Evidence()
                artifact = e.artifacts["100"][0]
                data = e.bytes[artifact["id"]]
                if case == "bad-header": data = b"invalid" * 20
                if case in ("zip", "traversal", "symlink"):
                    stream = io.BytesIO()
                    name = "../" + artifact["name"] if case == "traversal" else artifact["name"]
                    info = zipfile.ZipInfo(name)
                    if case == "symlink": info.create_system = 3; info.external_attr = 0o120777 << 16
                    with zipfile.ZipFile(stream, "w") as archive: archive.writestr(info, data)
                    data = stream.getvalue()
                e.bytes[artifact["id"]] = data
                artifact.update(size_in_bytes=len(data), digest="sha256:" + hashlib.sha256(data).hexdigest())
                if case == "bad-digest": artifact["digest"] = "sha256:" + "0" * 64
                module.api = e.api
                def fake_run(*args, **kwargs): e.download(artifact, kwargs["stdout"])
                with tempfile.TemporaryDirectory() as directory, patch.object(module.subprocess, "run", fake_run):
                    root = Path(directory); downloads = root / "downloads"; downloads.mkdir(); assets = root / "assets"; assets.mkdir()
                    if case == "collision": (assets / artifact["name"]).write_bytes(b"preserve")
                    try:
                        kwargs = {"api": e.api} if module is self.new else {}
                        path = module.collect(artifact, e.runs["windows"], "windows-x86_64", downloads, assets, **kwargs)
                        results.append((True, path.read_bytes()))
                    except (RuntimeError, FileExistsError) as error:
                        results.append((False, type(error).__name__))
            self.assertEqual(results[0], results[1], case)
            self.assertEqual(results[0][0], case in ("raw", "zip"), case)

    def test_preflight_is_read_only_and_rejects_missing_evidence(self):
        for mutation in (None, "missing-mode", "duplicate-installer", "wrong-architecture", "bad-digest", "wrong-candidate"):
            e = Evidence()
            if mutation == "missing-mode": e.artifacts["100"].pop()
            if mutation == "duplicate-installer": e.artifacts["100"].append(e.artifacts["100"][0])
            if mutation == "wrong-architecture": e.artifacts["200"][0]["name"] = "FreeDV-W2MWS-test-aarch64.AppImage"
            if mutation == "bad-digest": e.artifacts["100"][0]["digest"] = "sha256:" + "0" * 64
            if mutation == "wrong-candidate": e.runs["windows"]["head_sha"] = "b" * 40
            if mutation:
                with self.assertRaises((RuntimeError, KeyError)):
                    self.new.preflight(CANDIDATE, "100", "200", api=e.api, list_all=e.list_all, download_payload=e.download)
            else:
                with patch.object(self.new.subprocess, "run", side_effect=AssertionError("Unexpected process/write action")):
                    report = self.new.preflight(CANDIDATE, "100", "200", api=e.api, list_all=e.list_all, download_payload=e.download)
                self.assertEqual(len(report["installers"]), 4)
                self.assertEqual(set(report["reference_evidence"]["linux"]), {"RADEV1", "RADEV2"})

    def test_historical_metadata_never_downloads_or_grants_production_eligibility(self):
        e = Evidence()
        with patch.object(self.new, "collect", side_effect=AssertionError("must not download")), \
             patch.object(self.new.subprocess, "run", side_effect=AssertionError("must not invoke transport")):
            result = self.new.historical_metadata(CANDIDATE, "100", "200", api=e.api, list_all=e.list_all)
        self.assertEqual(result["mode"], "historical_metadata")
        self.assertEqual(result["payload_verification"], "not_performed")
        self.assertFalse(result["production_eligible"])
        self.assertNotEqual(result["schema"], "w2mws-ci-release-preflight")
        self.assertEqual(len(result["installer_metadata"]), 4)
        e.artifacts["100"][-1]["expired"] = True
        with self.assertRaisesRegex(RuntimeError, "Expired"):
            self.new.historical_metadata(CANDIDATE, "100", "200", api=e.api, list_all=e.list_all)

    def test_full_production_preflight_still_verifies_all_eight_payloads(self):
        e = Evidence(); downloads = []
        def download(artifact, stream):
            downloads.append(artifact["id"]); e.download(artifact, stream)
        result = self.new.preflight(CANDIDATE, "100", "200", api=e.api, list_all=e.list_all, download_payload=download)
        self.assertEqual(len(downloads), 8)
        self.assertEqual(len(set(downloads)), 8)
        self.assertEqual(result["schema"], "w2mws-ci-release-preflight")
        first = e.artifacts["100"][0]
        e.bytes[first["id"]] = b"changed payload"
        with self.assertRaises(RuntimeError):
            self.new.preflight(CANDIDATE, "100", "200", api=e.api, list_all=e.list_all, download_payload=e.download)

    def test_appimage_slice_and_inventory_failures_match(self):
        e = Evidence()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.AppImage"
            path.write_bytes(e.bytes[e.artifacts["200"][0]["id"]])
            self.assertTrue(self.same_result(lambda: self.old.validate_installer(path, "linux-x86_64"),
                                            lambda: self.new.validate_installer(path, "linux-x86_64"))[0])
            self.assertFalse(self.same_result(lambda: self.old.validate_installer(path, "linux-arm64"),
                                             lambda: self.new.validate_installer(path, "linux-arm64"))[0])
        for values in (e.artifacts["100"], e.artifacts["100"] + [e.artifacts["100"][0]]):
            self.same_result(lambda: self.old.select_installers("windows", values, e.runs["windows"]),
                             lambda: self.new.select_installers("windows", values, e.runs["windows"]))


class TrustedLoader(unittest.TestCase):
    def test_only_automation_revision_is_loaded_and_recorded(self):
        ns = assembler()
        source = POLICY_PATH.read_bytes(); blob = hashlib.sha1(b"blob " + str(len(source)).encode() + b"\0" + source).hexdigest()
        revision = "c" * 40
        def api(path):
            self.assertEqual(path, f"contents/scripts/release/verification.py?ref={revision}")
            return {"type": "file", "path": "scripts/release/verification.py", "sha": blob, "size": len(source),
                    "encoding": "base64", "content": base64.encodebytes(source).decode()}
        with patch.dict(os.environ, GITHUB_WORKFLOW_SHA=revision, GITHUB_REPOSITORY=ns["REPO"]), patch.dict(ns, api=api):
            module, record = ns["load_verification_contract"]()
        self.assertNotEqual(revision, CANDIDATE)
        self.assertEqual(record["sha256"], hashlib.sha256(source).hexdigest())
        self.assertTrue(callable(module.preflight))

    def test_local_contract_requires_reviewed_revision_bytes(self):
        module = load(POLICY_PATH)
        revision = "c" * 40
        with patch.object(module.subprocess, "check_output", return_value=POLICY_PATH.read_bytes()) as command:
            self.assertEqual(module.trusted_local_contract(revision)["automation_revision"], revision)
            self.assertEqual(command.call_args.args[0][-1], revision + ":scripts/release/verification.py")
        with patch.object(module.subprocess, "check_output", return_value=b"unreviewed"):
            with self.assertRaises(RuntimeError): module.trusted_local_contract(revision)

    def test_corrupt_blob_and_wrong_repository_rejected(self):
        ns = assembler()
        data = {"type": "file", "path": "scripts/release/verification.py", "sha": "0" * 40,
                "size": 1, "encoding": "base64", "content": base64.b64encode(b"#").decode()}
        for repository in (ns["REPO"], "untrusted/repo"):
            with patch.dict(os.environ, GITHUB_WORKFLOW_SHA="c" * 40, GITHUB_REPOSITORY=repository), patch.dict(ns, api=lambda _: data):
                with self.assertRaises(RuntimeError): ns["load_verification_contract"]()


@unittest.skipUnless(os.environ.get("W2MWS_RELEASE_EVIDENCE_DIR"), "Optional retained .26 evidence not supplied")
class RetainedEquivalence(unittest.TestCase):
    setUp = Equivalence.setUp
    same_result = Equivalence.same_result
    def test_retained_successful_26_runs_jobs_artifacts_and_references(self):
        root = Path(os.environ["W2MWS_RELEASE_EVIDENCE_DIR"])
        for platform in ("windows", "linux"):
            run = json.loads((root / f"{platform}-run.json").read_text())
            jobs = json.loads((root / f"{platform}-jobs.json").read_text())
            self.assertTrue(self.same_result(lambda: self.old.validate_dual_mode_jobs(platform, jobs),
                                            lambda: self.new.validate_dual_mode_jobs(platform, jobs))[0])
            artifacts = json.loads((root / f"{platform}-artifacts.json").read_text())["artifacts"]
            # Freeze the observation time for durable historical regression evidence;
            # live preflight and the assembler always use the actual current time.
            class ObservationTime(datetime):
                @classmethod
                def now(cls, tz=None): return cls(2026, 12, 20, tzinfo=timezone.utc)
            with patch.object(self.old, "datetime", ObservationTime), patch.object(self.new, "datetime", ObservationTime):
                self.same_result(lambda: self.old.select_installers(platform, artifacts, run),
                                 lambda: self.new.select_installers(platform, artifacts, run))
                for mode in ("RADEV1", "RADEV2"):
                    artifact = self.new.reference_artifact(artifacts, mode)
                    self.same_result(lambda: self.old.validate_artifact(artifact, run), lambda: self.new.validate_artifact(artifact, run))
                    data = (root / f"{platform}-reference-{mode}.download").read_bytes()
                    self.assertEqual("sha256:" + hashlib.sha256(data).hexdigest(), artifact["digest"])
                    if zipfile.is_zipfile(io.BytesIO(data)):
                        with zipfile.ZipFile(io.BytesIO(data)) as archive: data = archive.read("baseline-evidence.json")
                    record = json.loads(data)
                    self.same_result(lambda: self.old.validate_reference(record, mode, CANDIDATE),
                                     lambda: self.new.validate_reference(record, mode, CANDIDATE))
            self.old.api = lambda _: run if _ == f"actions/runs/{run['id']}" else {"id": run["workflow_id"]}
            self.old.list_all = lambda *_: jobs
            self.same_result(lambda: self.old.validate_run(platform, str(run["id"]), f"cmake-{platform}.yml"),
                             lambda: self.new.validate_ci_run(platform, str(run["id"]), f"cmake-{platform}.yml", CANDIDATE,
                                 self.old.api, self.old.list_all)[0])


class ProductionReferenceProfile(unittest.TestCase):
    def test_historical_and_production_do_not_cross(self):
        policy = load(POLICY_PATH)
        self.assertEqual(policy.release_profile("v3.0-dev-W2MWS.26"), "historical")
        self.assertEqual(policy.release_profile("v3.0.0-W2MWS.27"), "production")
        for tag in ("v3.0-dev-W2MWS.27", "v3.0.0-W2MWS.26", "v3.0.0", "v3.0.0-W2MWS.27-extra"):
            with self.assertRaises(RuntimeError): policy.release_profile(tag)
        for mode in ("RADEV1", "RADEV2"):
            old = reference(mode)
            policy.validate_reference(old, mode, CANDIDATE, "historical")
            with self.assertRaises(RuntimeError): policy.validate_reference(old, mode, CANDIDATE, "production")
            new = dict(old, rade_c_commit="9d7a950dd6139d3a054a57a98aa19fae52471f6c")
            policy.validate_reference(new, mode, CANDIDATE, "production")
            with self.assertRaises(RuntimeError): policy.validate_reference(new, mode, CANDIDATE, "historical")
            for field, value in (("rade_c_commit", "0"*40), ("source_commit", "b"*40), ("mode", "wrong")):
                with self.assertRaises(RuntimeError): policy.validate_reference(dict(new, **{field:value}), mode, CANDIDATE, "production")


if __name__ == "__main__":
    unittest.main()
