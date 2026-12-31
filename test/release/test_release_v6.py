"""W2MWS.28 contract sources. Offline fixtures; no application execution."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import unittest
import tempfile
import types
from unittest.mock import patch

from test_w2mws_release import assembler, linux_jobs, windows_jobs, job, production_v5_manifest, REPO, CANDIDATE
from test_verification_contract import load, POLICY_PATH, reference, Evidence
import test_native_macos_release as native_tests

TAG = "v3.0.1-W2MWS.28"
BASE = "01468cc4dc58e8a07af1451ae51c0504f085f27b"
SERVER = "d4f77fb0a125425d7fcd8d592ac2c4764e87f511"
STEPS = ("System with GTK, chosen automatically",
         "System with GTK, bundled GTK chosen with FREEDV_APPIMAGE_GTK",
         "System without GTK, chosen automatically")


def production_v6_manifest():
    """Synthetic fixture, never written as production provenance."""
    manifest = json.loads(json.dumps(production_v5_manifest()).replace(
        "v3.0.0-W2MWS.27", TAG).replace("3.0.0-W2MWS.27", "3.0.1-W2MWS.28").replace(
        "3.0.27", "3.0.28").replace("43761e38920012c790c4941e39e1b0b2a2cefd59", BASE))
    manifest.update(schema_version=6, validation_profile="w2mws-local-macos-release-v6")
    manifest["validator"]["sha256"] = assembler()["LOCAL_VALIDATOR_SHA256"][6]
    release = manifest["release_spec"]
    release["release_number"] = 28
    release["bundle_version_basis"]["source_W2MWS_RELEASE_NUMBER"] = 28
    for identity in (release["bundle_metadata"], manifest["generated_application"]["identity"],
                     manifest["packaged_application"]["identity"]):
        identity["CFBundleShortVersionString"] = "3.0.1"
    path = REPO / "test/gui/freedvtest/reporter.py"
    manifest["dependencies"]["reporter_test_server"] = {
        "repository": "https://bitbucket.org/tmiw/freedv-reporter.git", "commit": SERVER,
        "scope": "test-only recipe declaration; not a native build dependency",
        "declaration": {"path": "<checkout>/test/gui/freedvtest/reporter.py", "size": path.stat().st_size,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}}
    return manifest


def source_api(request):
    prefix, ref = request.split("?ref=")
    if ref != CANDIDATE:
        raise AssertionError("Unexpected candidate")
    allowed = {"CMakeLists.txt", "cmake/wxWidgets-Direct2D-color-font.patch", "test/gui/freedvtest/reporter.py"}
    path = prefix.removeprefix("contents/")
    if prefix != "contents/" + path or path not in allowed:
        raise AssertionError("Unexpected source request: " + request)
    raw = (REPO / path).read_bytes()
    return {"encoding": "base64", "content": base64.b64encode(raw).decode(),
            "sha": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


class V6Contract(unittest.TestCase):
    def setUp(self):
        self.policy = load(POLICY_PATH)

    def test_profiles_and_cross_era_rejection(self):
        self.assertEqual(self.policy.release_profile(TAG), "production-v6")
        self.assertEqual(assembler()["release_contract"](TAG), 6)
        for tag in ("v3.0.0-W2MWS.28", "v3.0.1-W2MWS.27", "v3.0-dev-W2MWS.28", "v3.0.1-W2MWS.29"):
            with self.subTest(tag=tag), self.assertRaises(RuntimeError):
                self.policy.release_profile(tag)
        for mode in ("RADEV1", "RADEV2"):
            evidence = dict(reference(mode), rade_c_commit=self.policy.reference_revision("production-v6"))
            self.policy.validate_reference(evidence, mode, CANDIDATE, "production-v6")
            with self.assertRaises(RuntimeError):
                self.policy.validate_reference(dict(evidence, mode="wrong"), mode, CANDIDATE, "production-v6")

    def test_exact_gtk_jobs_and_every_step_required_only_in_v6(self):
        old = linux_jobs()
        self.assertEqual(len(self.policy.validate_profile_jobs("linux", old)), 38)
        with self.assertRaises(RuntimeError):
            self.policy.validate_profile_jobs("linux", old, "production-v6")
        gtk = [job(f"check-appimage-gtk ({os_name})", dict.fromkeys(STEPS, "success"))
               for os_name in ("ubuntu-24.04", "ubuntu-24.04-arm")]
        jobs = old + gtk
        self.assertEqual(len(self.policy.validate_profile_jobs("linux", jobs, "production-v6")), 40)
        self.assertEqual(len(self.policy.validate_profile_jobs("windows", windows_jobs(), "production-v6")), 16)
        for index in (-2, -1):
            for conclusion in ("failure", "skipped"):
                for step in range(3):
                    wrong = copy.deepcopy(jobs)
                    wrong[index]["steps"][step]["conclusion"] = conclusion
                    with self.subTest(index=index, conclusion=conclusion, step=step), self.assertRaises(RuntimeError):
                        self.policy.validate_profile_jobs("linux", wrong, "production-v6")
            wrong = jobs + [copy.deepcopy(jobs[index])]
            with self.assertRaises(RuntimeError):
                self.policy.validate_profile_jobs("linux", wrong, "production-v6")
            wrong = jobs[:index] + jobs[index + 1:] if index != -1 else jobs[:-1]
            with self.assertRaises(RuntimeError):
                self.policy.validate_profile_jobs("linux", wrong, "production-v6")

    def test_reporter_declaration_is_candidate_bound_and_hash_bound(self):
        result = self.policy.reporter_recipe(CANDIDATE, source_api)
        self.assertEqual(result["commit"], SERVER)
        self.assertEqual(result["scope"], "test-only recipe declaration; not a native build dependency")
        for field, value in (("sha", "0" * 40), ("content", base64.b64encode(b'wrong pin').decode())):
            def bad(request):
                return dict(source_api(request), **{field: value})
            with self.assertRaises(RuntimeError):
                self.policy.reporter_recipe(CANDIDATE, bad)

    def test_v6_preflight_and_historical_inspection_use_the_selected_matrix(self):
        evidence = Evidence()
        evidence.jobs["200"] += [job(f"check-appimage-gtk ({os_name})", dict.fromkeys(STEPS, "success"))
                                 for os_name in ("ubuntu-24.04", "ubuntu-24.04-arm")]
        for artifacts in evidence.artifacts.values():
            for artifact in artifacts:
                if artifact["name"].startswith("reference-"):
                    raw = json.loads(evidence.bytes[artifact["id"]])
                    raw["rade_c_commit"] = self.policy.reference_revision("production-v6")
                    payload = json.dumps(raw).encode()
                    evidence.bytes[artifact["id"]] = payload
                    artifact.update(size_in_bytes=len(payload), digest="sha256:" + hashlib.sha256(payload).hexdigest())
        def api(path):
            return source_api(path) if path.startswith("contents/") else evidence.api(path)
        with patch.object(self.policy, "collect", side_effect=AssertionError("Payload download during historical inspection")):
            result = self.policy.historical_metadata(CANDIDATE, "100", "200", api=api,
                list_all=evidence.list_all, profile="production-v6")
        self.assertFalse(result["production_eligible"])
        self.assertEqual(result["payload_verification"], "not_performed")
        self.assertEqual(result["reporter_test_server"]["commit"], SERVER)
        downloaded = []
        def download(artifact, stream):
            downloaded.append(artifact["id"])
            evidence.download(artifact, stream)
        result = self.policy.preflight(CANDIDATE, "100", "200", api=api,
            list_all=evidence.list_all, download_payload=download, profile="production-v6")
        self.assertEqual(len(set(downloaded)), 8)
        self.assertEqual(len(result["verification"]["linux"]), 40)
        evidence.jobs["200"][-1]["steps"][0]["conclusion"] = "skipped"
        with self.assertRaises(RuntimeError):
            self.policy.preflight(CANDIDATE, "100", "200", api=api,
                list_all=evidence.list_all, download_payload=download, profile="production-v6")

    def test_full_v6_manifest_and_integrity_rejections(self):
        ns = assembler()
        ns["TAG"] = TAG
        manifest = production_v6_manifest()
        spec = {"tag": TAG, "build_commit": CANDIDATE, "release_commit": CANDIDATE,
                "application_version": "3.0.1-W2MWS.28", "sha256": manifest["dmg"]["sha256"]}
        with patch.dict(ns, api=source_api):
            ns["validate_manifest_identity"](manifest, spec)
            ns["validate_local_v4"](manifest, spec)
            for key, value in (("base_commit", "43761e38920012c790c4941e39e1b0b2a2cefd59"),
                               ("sha256", "0" * 64), ("postimages", {})):
                wrong = copy.deepcopy(manifest)
                wrong["dependencies"]["backend_patch"][key] = value
                with self.subTest(key=key), self.assertRaises(RuntimeError):
                    ns["validate_local_v4"](wrong, spec)
            for key, value in (("commit", "0" * 40), ("repository", "https://wrong.invalid")):
                wrong = copy.deepcopy(manifest)
                wrong["dependencies"]["reporter_test_server"][key] = value
                with self.assertRaises(RuntimeError): ns["validate_local_v4"](wrong, spec)
            wrong = copy.deepcopy(manifest)
            wrong["dependencies"]["reporter_test_server"]["declaration"]["sha256"] = "0" * 64
            with self.assertRaises(RuntimeError): ns["validate_local_v4"](wrong, spec)
            for schema in (4, 5):
                wrong = copy.deepcopy(manifest)
                wrong.update(schema_version=schema)
                wrong["validator"]["sha256"] = ns["LOCAL_VALIDATOR_SHA256"][schema]
                with self.assertRaises(RuntimeError): ns["validate_manifest_identity"](wrong, spec)
            wrong = copy.deepcopy(manifest)
            wrong["validator"]["sha256"] = "0" * 64
            with self.assertRaises(RuntimeError): ns["validate_manifest_identity"](wrong, spec)

    def test_native_profile_preserves_historical_checksums(self):
        native = native_tests.native
        self.assertEqual(native.validator_contract(26)[0], 4)
        self.assertEqual(native.validator_contract(27)[0], 5)
        self.assertEqual(native.validator_contract(28), (6, assembler()["LOCAL_VALIDATOR_SHA256"][6]))
        with self.assertRaises(RuntimeError): native.validator_contract(29)
        with tempfile.TemporaryDirectory() as folder:
            release = object.__new__(native.Release)
            release.root = Path(folder)
            release.state = {"inputs": {"release_number": 28, "candidate": CANDIDATE}}
            release.dmg.parent.mkdir()
            release.dmg.write_bytes(b"simulated-only DMG")
            self.assertEqual(release.tag, TAG)
            self.assertEqual(release.runtime_base()["application_version"], "3.0.1-W2MWS.28")

    def test_native_v6_manifest_consumer_and_stale_profiles(self):
        native = native_tests.native
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = production_v6_manifest()
            dmg = root / "FreeDV-W2MWS.28-macos.dmg"
            dmg.write_bytes(b"simulated-only DMG")
            manifest["dmg"].update(filename=dmg.name, size=dmg.stat().st_size,
                                   sha256=native.contract.sha256(dmg), expected_sha256=native.contract.sha256(dmg))
            runtime = {key: value for key, value in manifest["runtime_testing"].items() if key != "evidence_input"}
            runtime.update(dmg_sha256=native.contract.sha256(dmg))
            runtime_path = root / "runtime.json"
            native.atomic_json(runtime_path, runtime)
            manifest["runtime_testing"] = dict(runtime, evidence_input={"sha256": native.contract.sha256(runtime_path)})
            refs = root / "refs.json"
            native.atomic_json(refs, manifest["ci_artifact_references"]["artifacts"])
            path = root / "manifest.json"
            subject = types.SimpleNamespace(state={"inputs": {"release_number": 28}}, tag=TAG, dmg=dmg, checkout=REPO,
                runtime_base=lambda: {"application_version": "3.0.1-W2MWS.28", "build_commit": CANDIDATE,
                                      "dmg_sha256": native.contract.sha256(dmg)},
                ci_files=lambda: (None, refs), current=lambda stage: {"result": {"report": str(runtime_path)}},
                own_path=Path, check_runtime=lambda report: runtime)
            native.atomic_json(path, manifest)
            self.assertEqual(native.Release.check_manifest(subject, path), manifest)
            for schema in (4, 5):
                wrong = copy.deepcopy(manifest)
                wrong["schema_version"] = schema
                native.atomic_json(path, wrong)
                with self.assertRaises(RuntimeError): native.Release.check_manifest(subject, path)
            wrong = copy.deepcopy(manifest)
            wrong["dependencies"]["backend_patch"]["base_commit"] = "0" * 40
            native.atomic_json(path, wrong)
            with self.assertRaises(RuntimeError): native.Release.check_manifest(subject, path)


if __name__ == "__main__":
    unittest.main()
