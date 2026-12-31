"""Phase 4 tests: filesystem fixtures and fake GitHub/validator only."""
from contextlib import redirect_stdout
import base64
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import types
import unittest
from unittest.mock import patch

import test_native_macos_release as phase3
from test_w2mws_release import production_v5_manifest

SandboxRelease, FakeRunner, native = phase3.SandboxRelease, phase3.FakeRunner, phase3.native


class GitHub:
    def __init__(self):
        self.release = None
        self.asset_data = {}
        self.records = {}
        self.writes = []
        self.runs = []
        self.revision = "c" * 40
        self.fail_upload = False
        self.dispatch_mode = "success"
        self.ref_exists = True
        self.ref_ambiguous = False

    def get(self, path):
        if path.startswith("releases?"): return [self.release] if self.release else []
        if path.startswith("releases/") and "/assets?" in path: return list(self.records.values())
        if path.startswith("git/matching-refs/"):
            kind = "heads" if "/heads/" in path else "tags"
            return [{"ref": f"refs/{kind}/reviewed", "object": {"type": "commit", "sha": self.revision}}] if self.ref_exists and (kind == "heads" or self.ref_ambiguous) else []
        if path.startswith("commits/"): return {"sha": self.revision}
        if path.startswith("contents/"):
            return {"encoding": "base64", "content": base64.b64encode(native.ASSEMBLER_RUN_NAME.encode()).decode()}
        if path == "actions/workflows/w2mws-release.yml": return {"id": 77}
        if path.startswith("actions/workflows/w2mws-release.yml/runs?"): return {"workflow_runs": self.runs}
        if path.startswith("actions/runs/"):
            matches = [r for r in self.runs if r["id"] == int(path.rsplit("/", 1)[1])]
            if not matches: raise RuntimeError("Workflow run not found")
            return matches[0]
        raise AssertionError("Unexpected GET " + path)

    def upload(self, path):
        self.writes.append(("upload", path.name))
        if path.name in self.records: raise AssertionError("Attempted overwrite")
        data = path.read_bytes()
        record = {"id": len(self.records) + 100, "name": path.name, "size": len(data), "state": "uploaded",
                  "digest": "sha256:" + hashlib.sha256(data).hexdigest(), "updated_at": "2027-01-01T00:00:00Z"}
        self.records[path.name] = record
        self.asset_data[record["id"]] = data
        if self.fail_upload:
            self.fail_upload = False
            raise RuntimeError("Upload response lost after successful write")

    def post_dispatch(self, payload):
        self.writes.append(("dispatch", copy.deepcopy(payload)))
        if self.dispatch_mode == "fail-before": raise RuntimeError("POST outcome unknown")
        if self.dispatch_mode != "no-run":
            args = payload["inputs"]
            run = {"id": 500 + len(self.runs), "workflow_id": 77, "path": ".github/workflows/w2mws-release.yml", "event": "workflow_dispatch", "head_sha": self.revision,
                   "head_branch": payload["ref"], "display_title": f"Assemble {args['tag']} | candidate {args['candidate_commit']} | macOS {args['macos_manifest_sha256']}",
                   "repository": {"full_name": native.contract.REPO}, "head_repository": {"full_name": native.contract.REPO},
                   "actor": {"login": "operator"}, "status": "queued", "conclusion": None, "html_url": "https://example.invalid/run"}
            self.runs.append(run)
            if self.dispatch_mode in ("duplicate", "duplicate-direct"): self.runs.append(dict(run, id=run["id"] + 1))
        if self.dispatch_mode == "fail-after": raise RuntimeError("POST response lost")
        if self.dispatch_mode == "wrong-return": return {"workflow_run_id": 999999}
        if self.dispatch_mode == "malformed": return {"workflow_run_id": "not-an-ID"}
        if self.dispatch_mode in ("no-run", "legacy", "duplicate"): return None
        return {"workflow_run_id": run["id"], "run_url": f"https://api.github.com/repos/{native.contract.REPO}/actions/runs/{run['id']}",
                "html_url": run["html_url"]}


class DeliveryRunner(FakeRunner):
    owner = None
    def run(self, args, *, capture=False, cwd=None, output=None):
        args = [str(x) for x in args]
        owner = type(self).owner
        if "--release-type" in args:
            self.calls.append(args)
            with self.log.open("a") as stream: stream.write("mock native validator output\n")
            folder = Path(args[args.index("--output-dir") + 1]); folder.mkdir()
            report = owner.manifest(Path(args[args.index("--runtime-report") + 1]), Path(args[args.index("--ci-artifact-references") + 1]))
            if owner.validation_fails: report["status"] = "failed"
            if owner.wrong_manifest: report["expected_build_commit"] = "b" * 40
            (folder / "stable27-local-validation.json").write_text(json.dumps(report))
            if owner.validation_fails: raise RuntimeError("mock validator failure")
            return ""
        if args[:3] == ["gh", "release", "create"]:
            owner.github.writes.append(("create", args[3]))
            owner.github.release = {"id": 12, "tag_name": owner.tag, "draft": True, "prerelease": False,
                                    "body": Path(args[args.index("--notes-file") + 1]).read_text()}
            return ""
        if args[:3] == ["gh", "release", "upload"]:
            owner.github.upload(Path(args[4])); return ""
        if args[:2] == ["gh", "api"]:
            if output is not None:
                asset = int(args[-1].rsplit("/", 1)[1]); output.write(owner.github.asset_data[asset]); return ""
            if args[-1] == "user": return json.dumps({"login": "operator"})
            if "POST" in args:
                self.calls.append(args)
                response = owner.github.post_dispatch(json.loads(Path(args[args.index("--input") + 1]).read_text()))
                return json.dumps(response) if response is not None else ""
        if args[:1] == ["git"] and "show" in args: return "Candidate release notes; preserve attribution."
        return super().run(args, capture=capture, cwd=cwd, output=output)


class DeliveryRelease(SandboxRelease):
    def preflight(self):
        super().preflight()
        refs = {"windows": {"run_id": "100", "x86_64_artifact_id": "1", "arm64_artifact_id": "2"},
                "linux": {"run_id": "200", "x86_64_artifact_id": "3", "arm64_artifact_id": "4"}}
        native.atomic_json(self.root / "ci-references.json", refs)
        native.atomic_json(self.root / "ci-preflight.json", {"ci_artifact_references": refs})
    def api(self, path): return self.github.get(path)
    def tag_identity(self): native.require(self.tag_ok, "Tag/candidate mismatch")
    def validator(self):
        native.require(not self.bad_validator, "Incorrect validator checksum")
        return self.fake_validator
    def manifest(self, runtime, refs):
        report = json.loads(runtime.read_text())
        manifest = production_v5_manifest()
        candidate = report["build_commit"]
        version = report["application_version"]
        number = self.state["inputs"]["release_number"]
        manifest.update(expected_build_commit=candidate, expected_release_commit=candidate, release_tag=self.tag)
        manifest["release_spec"].update(release_number=number, application_version=version)
        identity = manifest["release_spec"]["bundle_metadata"]
        identity.update(CFBundleVersion=f"3.0.{number}", CFBundleLongVersionString=version, CFBundleGetInfoString=version)
        manifest["release_spec"]["bundle_version_basis"]["source_W2MWS_RELEASE_NUMBER"] = number
        for key in ("generated_application", "packaged_application"): manifest[key]["identity"] = copy.deepcopy(identity)
        manifest["source"].update(build_commit=candidate, release_commit=candidate, github_release_tag_commit=candidate,
                                  candidate_commit=candidate, release_tag=self.tag)
        manifest["build_identity"].update(build_commit=candidate, recorded_abbreviation=candidate[:7])
        manifest["runtime_testing"] = dict(report, evidence_input={"path": str(runtime), "size": runtime.stat().st_size,
                                                                   "sha256": native.contract.sha256(runtime)})
        manifest["dmg"].update(sha256=report["dmg_sha256"], expected_sha256=report["dmg_sha256"],
                               filename=self.dmg.name, size=self.dmg.stat().st_size)
        manifest["ci_artifact_references"]["artifacts"] = json.loads(refs.read_text())
        manifest["ci_artifact_references"]["input"] = {"path": str(refs), "size": refs.stat().st_size, "sha256": native.contract.sha256(refs)}
        return manifest


@unittest.skipUnless(os.name == "posix", "Native workspace locking/symlinks require POSIX")
class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = phase3.NativeOrchestration(methodName="test_complete_then_resume_does_not_rebuild_or_repackage")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        f = self.fixture
        f.state["fixture_toolchain"]["developer_dir"] = f.state["inputs"]["developer_dir"]
        f.state["inputs"]["validator_dir"] = str(f.base / "validator")
        f.state["inputs"]["automation"] = {
            "automation_revision": "a" * 40, "orchestrator_sha256": hashlib.sha256(b"old script").hexdigest(),
            "sha256": hashlib.sha256(b"old contract").hexdigest(),
            # This case starts with the actual pre-correction trust pin before
            # building any disposable checkpoint evidence.
            "validator_sha256": ("c6eb223285832346dd309002868cdba78caa712c5fa8bb58c95c1a40748b2f01"
                if self._testMethodName == "test_automation_upgrade_preserves_immutable_build_identity"
                else native.VALIDATOR_V5_SHA256)}
        f.state["inputs_sha256"] = native.digest(f.state["inputs"])
        validator = f.base / "validator/validate_local_macos.py"; validator.parent.mkdir(); validator.write_text("FAKE, never executed")
        self.release = DeliveryRelease(f.workspace, f.state, DeliveryRunner)
        self.release.fake_validator = validator
        self.release.github = GitHub()
        self.release.tag_ok = True
        self.release.bad_validator = self.release.validation_fails = self.release.wrong_manifest = False
        DeliveryRunner.owner = self.release
        (f.workspace / "delivery").mkdir()
        with redirect_stdout(io.StringIO()): self.release.execute(None)
        self.args = types.SimpleNamespace(operator="Operator", report_reference="Actual manual report reference", architecture="arm64",
                                          opus_archive=None, wxwidgets_archive=None, assembler_ref="reviewed", assembler_revision="c" * 40, reconcile=False, confirm_run_id=None)

    def command(self, name, answer=None):
        if answer is None:
            answer = f"ATTEST {self.release.tag} {native.contract.sha256(self.release.dmg)} ALL 12 PASSED" if name == "attest" else f"APPROVE {name.upper()} {self.release.tag}"
        with redirect_stdout(io.StringIO()), patch("builtins.input", return_value=answer), patch.object(native.time, "sleep"):
            self.release.delivery_command(name, self.args, None)

    def validated(self): self.command("attest"); self.command("validate")
    def staged(self): self.validated(); self.command("stage")

    def test_attestation_is_explicit_and_validator_compatible(self):
        with self.assertRaisesRegex(RuntimeError, "not explicitly confirmed"): self.command("attest", "no")
        self.command("attest")
        report = self.release.check_runtime(self.release.own_path(self.release.current("attest")["result"]["report"]))
        self.assertEqual(report["coverage"], list(native.CHECKLIST))
        self.assertEqual(len(report["coverage"]), 12)
        self.assertEqual(report["waveform_modes"], ["RADEV1", "RADEV2"])
        self.assertFalse(report["executed_by_this_validator"])
        self.assertIn("Operator", report["source"])

    def test_v4_manifest_rejected_for_production_27(self):
        self.validated()
        path = self.release.own_path(self.release.current("validate")["result"]["manifest"])
        manifest = json.loads(path.read_text())
        for key, value in (("schema_version", 4),
                           ("validation_profile", "w2mws-local-macos-release-v4"),
                           ("validator", {"sha256": native.VALIDATOR_SHA256})):
            changed = copy.deepcopy(manifest)
            changed[key] = value
            negative = path.parent / "SIMULATED-V4-PROFILE.json"
            native.atomic_json(negative, changed)
            with self.subTest(field=key), self.assertRaisesRegex(RuntimeError, "manifest identity/integrity"):
                self.release.check_manifest(negative)

    def test_missing_operator_and_missing_or_incomplete_attestation(self):
        with self.assertRaisesRegex(RuntimeError, "attest"): self.command("validate")
        self.args.operator = " "
        with self.assertRaisesRegex(RuntimeError, "operator identification"): self.command("attest")
        self.args.operator = "Operator"; self.command("attest")
        path = self.release.own_path(self.release.current("attest")["result"]["report"])
        report = json.loads(path.read_text()); report["coverage"] = []; path.write_text(json.dumps(report))
        with self.assertRaises(RuntimeError): self.command("validate")
        self.assertIsNone(self.release.current("attest"))

    def test_changed_dmg_invalidates_attestation_and_blocks_writes(self):
        self.validated()
        self.release.dmg.write_bytes(b"changed")
        with self.assertRaises(RuntimeError): self.command("stage")
        self.assertIsNone(self.release.current("attest"))
        self.assertEqual(self.release.github.writes, [])

    def test_failed_validation_preserves_attempts_and_never_rebuilds(self):
        self.command("attest")
        before = list(DeliveryRunner.calls)
        log = self.release.own_path(self.release.state["build_log"]); sealed = log.read_bytes()
        self.release.validation_fails = True
        with self.assertRaisesRegex(RuntimeError, "validator failure"): self.command("validate")
        self.release.validation_fails = False
        self.command("validate")
        self.assertEqual(len(self.release.state["stages"]["validate"]), 2)
        self.assertEqual(log.read_bytes(), sealed)
        self.assertEqual([c for c in DeliveryRunner.calls[len(before):] if c[:1] == ["cmake"]], [])
        self.assertEqual(len(list((self.release.root / "delivery").glob("validate-*/native"))), 2)

    def test_wrong_validator_checksum_and_manifest_identity(self):
        self.command("attest")
        with patch.object(DeliveryRelease, "validator", native.Release.validator):
            with self.assertRaisesRegex(RuntimeError, "checksum"): self.command("validate")
        self.release.wrong_manifest = True
        with self.assertRaisesRegex(RuntimeError, "manifest identity"): self.command("validate")
        self.assertIsNone(self.release.current("validate"))

    def test_changed_manifest_invalidates_validation_and_staging(self):
        self.staged()
        path = self.release.own_path(self.release.current("validate")["result"]["manifest"])
        path.write_text("{}")
        before = list(self.release.github.writes)
        with self.assertRaises(RuntimeError): self.command("stage")
        self.assertIsNone(self.release.current("validate"))
        self.assertIsNone(self.release.current("stage"))
        self.assertEqual(before, self.release.github.writes)

    def test_published_release_and_tag_mismatch_rejected(self):
        self.validated()
        self.release.github.release = {"id": 12, "tag_name": self.release.tag, "draft": False, "prerelease": False}
        with self.assertRaisesRegex(RuntimeError, "Published"): self.command("stage")
        self.release.github.release = None; self.release.tag_ok = False
        with self.assertRaisesRegex(RuntimeError, "Tag/candidate"): self.command("stage")
        self.assertEqual(self.release.github.writes, [])

    def test_stage_reuses_identical_assets_preserving_notes_and_unrelated_assets(self):
        self.validated()
        gh = self.release.github
        gh.release = {"id": 12, "tag_name": self.release.tag, "draft": True, "prerelease": False, "body": "Keep existing notes"}
        note = self.release.root / "delivery/note.txt"; note.write_text("unrelated evidence"); gh.upload(note)
        self.command("stage")
        before = list(gh.writes); self.command("stage")
        self.assertEqual(before, gh.writes)
        self.assertEqual(gh.release["body"], "Keep existing notes")
        self.assertIn("note.txt", gh.records)

    def test_differing_asset_collision_rejected_without_writes(self):
        self.staged()
        gh = self.release.github
        asset = gh.records[self.release.dmg.name]
        gh.asset_data[asset["id"]] = b"x" * asset["size"]
        before = list(gh.writes)
        with self.assertRaisesRegex(RuntimeError, "collision"): self.command("stage")
        self.assertEqual(before, gh.writes)

    def test_partial_upload_recovery_never_reuploads_identical_dmg(self):
        self.validated(); self.release.github.fail_upload = True
        with self.assertRaisesRegex(RuntimeError, "response lost"): self.command("stage")
        self.command("stage")
        uploads = [w[1] for w in self.release.github.writes if w[0] == "upload"]
        self.assertEqual(uploads.count(self.release.dmg.name), 1)
        self.assertEqual(len(self.release.current("stage")["result"]["assets"]), 2)

    def test_missing_stage_or_dispatch_approval_does_not_write(self):
        self.validated()
        with self.assertRaisesRegex(RuntimeError, "approval"): self.command("stage", "no")
        self.assertEqual(self.release.github.writes, [])
        self.command("stage"); before = list(self.release.github.writes)
        with self.assertRaisesRegex(RuntimeError, "approval"): self.command("dispatch", "no")
        self.assertEqual(before, self.release.github.writes)

    def test_assembler_revision_mismatch_rejected(self):
        self.staged(); self.args.assembler_revision = "b" * 40
        with self.assertRaisesRegex(RuntimeError, "reviewed revision"): self.command("dispatch")
        self.assertFalse(any(w[0] == "dispatch" for w in self.release.github.writes))

    def test_dispatch_records_run_not_assembly_success_and_prevents_duplicate(self):
        self.staged(); self.command("dispatch")
        record = self.release.current("dispatch")
        self.assertEqual(record["result"]["status"], "queued")
        self.assertIn("not been inferred", record["result"]["meaning"])
        self.command("dispatch")
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_lost_dispatch_response_is_reconciled_without_another_post(self):
        self.staged(); self.release.github.dispatch_mode = "fail-after"
        with self.assertRaisesRegex(RuntimeError, "response lost"): self.command("dispatch")
        self.args.reconcile = True
        with self.assertRaisesRegex(RuntimeError, "--confirm-run-id"): self.command("dispatch")
        self.args.confirm_run_id = self.release.github.runs[0]["id"]
        self.command("dispatch")
        self.assertIsNone(self.release.current("dispatch"))
        self.assertEqual(self.release.state["stages"]["dispatch"][-1]["reconciled_run_id"], self.args.confirm_run_id)
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_failed_post_is_ambiguous_and_never_blindly_retried(self):
        self.staged(); self.release.github.dispatch_mode = "fail-before"
        with self.assertRaisesRegex(RuntimeError, "outcome unknown"): self.command("dispatch")
        with self.assertRaisesRegex(RuntimeError, "ambiguous"): self.command("dispatch")
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_multiple_matching_runs_are_not_guessed(self):
        self.staged(); self.release.github.dispatch_mode = "duplicate"
        with self.assertRaisesRegex(RuntimeError, "no run identity"): self.command("dispatch")
        self.args.reconcile = True
        with self.assertRaisesRegex(RuntimeError, "ambiguous"): self.command("dispatch")
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_resume_stops_at_every_human_boundary(self):
        for action in (None, "attest", "validate", "stage", "dispatch"):
            if action: self.command(action)
            before = list(self.release.github.writes)
            validations = sum("--release-type" in c for c in DeliveryRunner.calls)
            with redirect_stdout(io.StringIO()): self.release.execute(None)
            self.assertEqual(before, self.release.github.writes)
            self.assertEqual(validations, sum("--release-type" in c for c in DeliveryRunner.calls))

    def test_successful_post_without_visible_run_requires_reconciliation(self):
        self.staged(); self.release.github.dispatch_mode = "no-run"
        with self.assertRaisesRegex(RuntimeError, "no run identity"): self.command("dispatch")
        with self.assertRaisesRegex(RuntimeError, "ambiguous"): self.command("dispatch")
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_draft_and_asset_lookups_follow_pagination(self):
        desired = {"id": 12, "tag_name": self.release.tag, "draft": True, "prerelease": False}
        def api(path):
            if path == "releases?per_page=100&page=1": return [{"tag_name": "other"}] * 100
            if path == "releases?per_page=100&page=2": return [desired]
            if path == "releases/12/assets?per_page=100&page=1": return [{"name": str(i)} for i in range(100)]
            if path == "releases/12/assets?per_page=100&page=2": return [{"name": "last"}]
            raise AssertionError(path)
        with patch.object(self.release, "api", side_effect=api):
            self.assertEqual(self.release.draft(), desired)
            self.assertEqual(len(self.release.assets(desired)), 101)

    def test_native_arguments_are_derived_and_outputs_unique(self):
        self.validated(); first = self.release.current("validate")
        self.command("validate"); second = self.release.current("validate")
        commands = [c for c in DeliveryRunner.calls if "--release-type" in c]
        self.assertEqual(len(commands), 2)
        self.assertNotEqual(first["directory"], second["directory"])
        for command in commands:
            def option(name): return command[command.index(name) + 1]
            self.assertEqual(option("--release-type"), "stable")
            self.assertEqual(option("--release-number"), "27")
            self.assertEqual(option("--tag"), self.release.tag)
            self.assertEqual(option("--expected-commit"), self.release.state["inputs"]["candidate"])
            self.assertEqual(option("--developer-dir"), self.release.state["inputs"]["developer_dir"])
            self.assertEqual(option("--build-log"), str(self.release.own_path(self.release.state["build_log"])))
            self.assertEqual(option("--dmg-sha256"), native.contract.sha256(self.release.dmg))

    def test_future_timestamp_and_wrong_test_architecture_rejected(self):
        self.command("attest")
        path = self.release.own_path(self.release.current("attest")["result"]["report"])
        report = json.loads(path.read_text())
        for key, value in (("reported_at_utc", "2999-01-01T00:00:00+00:00"), ("architecture", "x86_64")):
            path.write_text(json.dumps(dict(report, **{key: value})))
            with self.assertRaises(RuntimeError): self.release.check_runtime(path)

    def test_validator_change_invalidates_validation_not_attestation_or_build(self):
        self.staged(); self.release.bad_validator = True
        self.release.recheck_delivery()
        self.assertIsNotNone(self.release.current("attest"))
        self.assertIsNone(self.release.current("validate"))
        self.assertIsNone(self.release.current("stage"))
        self.assertEqual(self.release.verify_completed(), "package")

    def test_evidence_changed_during_approval_prevents_writes(self):
        self.validated()
        def approve(_prompt):
            self.release.dmg.write_bytes(b"modified during approval")
            return f"APPROVE STAGE {self.release.tag}"
        with redirect_stdout(io.StringIO()), patch("builtins.input", side_effect=approve):
            with self.assertRaisesRegex(RuntimeError, "inputs changed"):
                self.release.delivery_command("stage", self.args, None)
        self.assertEqual(self.release.github.writes, [])

    def test_dispatch_rechecks_asset_bytes_and_published_status(self):
        self.staged()
        gh = self.release.github
        gh.release["draft"] = False
        with self.assertRaisesRegex(RuntimeError, "Published"): self.command("dispatch")
        gh.release["draft"] = True
        asset = gh.records[self.release.dmg.name]
        gh.asset_data[asset["id"]] = b"x" * asset["size"]
        with self.assertRaisesRegex(RuntimeError, "collision"): self.command("dispatch")
        self.assertFalse(any(write[0] == "dispatch" for write in gh.writes))

    def test_missing_assembler_revision_is_actionable(self):
        self.staged(); self.args.assembler_revision = None
        with self.assertRaisesRegex(RuntimeError, "--assembler-revision"): self.command("dispatch")
        self.assertFalse(any(write[0] == "dispatch" for write in self.release.github.writes))

    def test_dispatch_payload_matches_existing_workflow_inputs_and_run_name(self):
        self.staged(); self.command("dispatch")
        workflow = (Path(native.__file__).resolve().parents[2] / ".github/workflows/w2mws-release.yml").read_text()
        self.assertIn(native.ASSEMBLER_RUN_NAME, workflow)
        import re
        inputs = workflow.split("    inputs:\n", 1)[1].split("\npermissions:", 1)[0]
        actual = set(re.findall(r"(?m)^      ([a-z0-9_]+):$", inputs))
        payload = next(write[1] for write in self.release.github.writes if write[0] == "dispatch")
        self.assertEqual(set(payload["inputs"]), actual)
        self.assertEqual(payload["inputs"]["macos_source"], "local")
        self.assertEqual(payload["ref"], self.args.assembler_ref)
        self.assertNotEqual(self.args.assembler_revision, payload["inputs"]["candidate_commit"])

    def test_automation_upgrade_preserves_immutable_build_identity(self):
        self.staged()
        old = {"automation_revision": "a" * 40, "orchestrator_sha256": hashlib.sha256(b"old script").hexdigest(),
               "sha256": hashlib.sha256(b"old contract").hexdigest(), "validator_sha256": "c6eb223285832346dd309002868cdba78caa712c5fa8bb58c95c1a40748b2f01"}
        self.release.state["inputs"]["automation"] = old
        identity = dict(old, automation_revision="b" * 40, orchestrator_sha256="c" * 64,
                        validator_sha256=native.VALIDATOR_V5_SHA256)
        frozen = copy.deepcopy(self.release.state["inputs"])
        self.assertEqual(native.digest(frozen), self.release.state["inputs_sha256"])
        attestation = copy.deepcopy(self.release.current("attest"))
        package = copy.deepcopy(self.release.current("package"))
        sealed_log = self.release.own_path(self.release.state["build_log"]).read_bytes()
        def historical(command): return b"old script" if command[-1].endswith(native.SCRIPT) else b"old contract"
        with patch.object(native, "automation_identity", return_value=identity), patch.object(native.subprocess, "check_output", side_effect=historical):
            with self.assertRaisesRegex(RuntimeError, "explicit reviewed"): native.accept_automation(self.release)
            native.accept_automation(self.release, identity["automation_revision"])
        self.assertEqual(self.release.state["inputs"], frozen)
        self.assertEqual(native.digest(frozen), self.release.state["inputs_sha256"])
        self.assertEqual(self.release.state["active_automation"], identity)
        self.assertEqual(len(self.release.state["automation_history"]), 1)
        self.assertEqual(self.release.current("attest"), attestation)
        self.assertEqual(self.release.current("package"), package)
        self.assertEqual(self.release.own_path(self.release.state["build_log"]).read_bytes(), sealed_log)
        self.assertIsNone(self.release.current("stage"))
        self.assertEqual(self.release.next_action(), "validate")
        self.assertIsNone(self.release.current("validate"))
        self.assertEqual(self.release.verify_completed(), "package")

    def test_refreshed_ci_invalidates_delivery_not_build_or_attestation(self):
        self.staged()
        before = native.digest(self.release.state["inputs"])
        report = {"ci_artifact_references": {"windows": {"run_id": "300"}, "linux": {"run_id": "400"}}}
        with patch.object(native.contract, "preflight", return_value=report): self.release.refresh_ci("300", "400")
        self.assertEqual(before, native.digest(self.release.state["inputs"]))
        self.assertIsNotNone(self.release.current("attest"))
        self.assertIsNone(self.release.current("validate"))
        self.assertIsNone(self.release.current("stage"))
        self.assertEqual(self.release.verify_completed(), "package")


    def test_orphan_directory_survives_crash_before_attempt_checkpoint(self):
        before = json.loads((self.release.root / "state.json").read_text())
        original = Path.mkdir
        def interrupt(path, *args, **kwargs):
            original(path, *args, **kwargs)
            if path.name == "attest-001":
                (path / "preserved.txt").write_text("interrupted evidence")
                raise KeyboardInterrupt("crash after mkdir")
        with patch.object(Path, "mkdir", new=interrupt):
            with self.assertRaises(KeyboardInterrupt): self.command("attest")
        self.release.state = before  # Model a new process loading the last durable checkpoint.
        self.command("attest")
        self.assertEqual(self.release.current("attest")["number"], 2)
        orphan = self.release.root / "delivery/attest-001/preserved.txt"
        self.assertEqual(orphan.read_text(), "interrupted evidence")
        self.assertTrue(self.release.state["orphan_attempt_paths"])

    def test_incomplete_server_side_upload_is_preserved_for_manual_review(self):
        self.staged(); gh = self.release.github
        asset = gh.records[self.release.dmg.name]
        asset["state"] = "starter"
        before = copy.deepcopy(gh.records); writes = list(gh.writes)
        with self.assertRaisesRegex(RuntimeError, "Incomplete"): self.command("stage")
        self.assertEqual(before, gh.records)
        self.assertEqual(writes, gh.writes)

    def test_ref_must_be_an_actual_unambiguous_branch_or_tag(self):
        self.staged(); gh = self.release.github
        for exists, ambiguous in ((False, False), (True, True)):
            gh.ref_exists, gh.ref_ambiguous = exists, ambiguous
            before = list(gh.writes)
            with self.assertRaisesRegex(RuntimeError, "actual branch or tag"): self.command("dispatch")
            self.assertEqual(before, gh.writes)

    def test_annotated_assembler_tag_is_peeled_without_modification(self):
        gh = self.release.github
        def api(path):
            if path.startswith("git/matching-refs/heads/"): return []
            if path.startswith("git/matching-refs/tags/"): return [{"ref": "refs/tags/reviewed", "object": {"type": "tag", "sha": "d" * 40}}]
            if path == "git/tags/" + "d" * 40: return {"object": {"type": "commit", "sha": gh.revision}}
            return gh.get(path)
        with patch.object(self.release, "api", side_effect=api):
            self.assertEqual(self.release.reviewed_assembler("reviewed", gh.revision), 77)
        self.assertEqual(gh.writes, [])

    def test_dispatch_uses_versioned_direct_response_and_verifies_identity(self):
        self.staged(); self.command("dispatch")
        attempt = self.release.current("dispatch")
        self.assertEqual(attempt["response"]["workflow_run_id"], attempt["result"]["id"])
        self.assertEqual(self.release.verified_intent(attempt), attempt["intent"])
        self.assertEqual(attempt["intent"]["ref_identity"]["ref"], "refs/heads/reviewed")
        post = next(c for c in DeliveryRunner.calls if "POST" in c)
        self.assertIn("X-GitHub-Api-Version: 2026-03-10", post)

    def test_malformed_or_wrong_direct_response_never_allows_redispatch(self):
        self.staged(); self.release.github.dispatch_mode = "malformed"
        with self.assertRaisesRegex(RuntimeError, "Malformed dispatch response"): self.command("dispatch")
        with self.assertRaisesRegex(RuntimeError, "ambiguous"): self.command("dispatch")
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_direct_run_with_wrong_revision_is_rejected(self):
        self.staged(); original = self.release.github.post_dispatch
        def post(payload):
            result = original(payload)
            self.release.github.runs[-1]["head_sha"] = "e" * 40
            return result
        with patch.object(self.release.github, "post_dispatch", side_effect=post):
            with self.assertRaisesRegex(RuntimeError, "Returned workflow run"): self.command("dispatch")
        self.assertIsNone(self.release.current("dispatch"))

    def test_historical_reconciliation_needs_no_current_build_or_ci_and_does_not_restore_eligibility(self):
        self.staged(); self.command("dispatch")
        attempt = self.release.current("dispatch")
        self.release.invalidate("validate", "Expired historical delivery evidence")
        status = attempt["status"]
        self.release.dmg.unlink()
        self.release.own_path(self.release.state["build_log"]).unlink()
        self.release.state.pop("toolchain")
        self.release.bad_validator = True
        self.args.reconcile = True
        with patch.object(self.release, "verify_completed", side_effect=AssertionError("must not inspect build")), \
             patch.object(self.release, "resume_preflight", side_effect=AssertionError("must not inspect CI")), \
             patch.object(self.release, "validator", side_effect=AssertionError("must not require external validator")):
            self.command("dispatch")
        self.assertEqual(attempt["status"], status)
        self.assertIsNone(self.release.current("validate"))
        self.assertIsNone(self.release.current("dispatch"))
        self.assertFalse(attempt["reconciliations"][-1]["eligibility_restored"])
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_changed_intent_or_receipt_prevents_historical_reconciliation(self):
        self.staged(); self.command("dispatch"); self.args.reconcile = True
        attempt = self.release.current("dispatch")
        intent = self.release.own_path(attempt["intent_file"]); original = intent.read_bytes()
        intent.write_bytes(b"{}")
        with self.assertRaisesRegex(RuntimeError, "intent file changed"): self.command("dispatch")
        intent.write_bytes(original)
        receipt = self.release.own_path(attempt["files"][0]["path"]); receipt.write_bytes(b"{}")
        with self.assertRaisesRegex(RuntimeError, "receipt changed"): self.command("dispatch")
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_full_realistic_v5_fixture_passes_the_actual_assembler_contract(self):
        from test_w2mws_release import assembler
        self.validated()
        ns = assembler(); root = Path(native.__file__).resolve().parents[2]
        ns.update(CANDIDATE=self.release.state["inputs"]["candidate"], TAG=self.release.tag, contract=native.contract)
        def api(path):
            if path.startswith("contents/CMakeLists.txt?"):
                value = (root / "CMakeLists.txt").read_text().replace("set(W2MWS_RELEASE_NUMBER 28)", "set(W2MWS_RELEASE_NUMBER 27)").replace("set(PROJECT_VERSION 3.0.1)", "set(PROJECT_VERSION 3.0.0)")
            elif path.startswith("contents/cmake/wxWidgets-Direct2D-color-font.patch?"):
                value = (root / "cmake/wxWidgets-Direct2D-color-font.patch").read_text()
            else: raise AssertionError(path)
            return {"encoding": "base64", "content": base64.b64encode(value.encode()).decode()}
        ns["api"] = api
        path = self.release.own_path(self.release.current("validate")["result"]["manifest"])
        manifest = json.loads(path.read_text())
        spec = {"tag": self.release.tag, "build_commit": ns["CANDIDATE"], "release_commit": ns["CANDIDATE"],
                "application_version": self.release.runtime_base()["application_version"], "dmg": self.release.dmg.name,
                "sha256": native.contract.sha256(self.release.dmg), "ci_artifact_references": manifest["ci_artifact_references"]["artifacts"]}
        self.assertEqual(ns["validate_local_manifest"](spec, path, self.release.dmg), manifest)
        for group in ("dependencies", "build_configuration", "source", "generated_application", "runtime_testing"):
            malformed = copy.deepcopy(manifest); del malformed[group]
            negative = path.parent / "SIMULATED-INCOMPLETE.json"; native.atomic_json(negative, malformed)
            with self.assertRaises((KeyError, RuntimeError)): ns["validate_local_manifest"](spec, negative, self.release.dmg)


    def test_direct_response_disambiguates_duplicate_looking_runs(self):
        self.staged(); self.release.github.dispatch_mode = "duplicate-direct"
        self.command("dispatch")
        self.assertEqual(len(self.release.github.runs), 2)
        self.assertEqual(self.release.current("dispatch")["result"]["id"], self.release.github.runs[0]["id"])

    def test_historical_cli_does_not_require_validator_toolchain_or_build(self):
        self.staged(); self.command("dispatch")
        self.release.invalidate("validate", "historical evidence expired")
        self.release.state.pop("toolchain")
        self.release.dmg.unlink()
        self.release.fake_validator.unlink()
        self.release.state.update(schema="w2mws-native-build", schema_version=1, workspace=str(self.release.root))
        self.release.save()
        def existing(root, state):
            self.release.state = state
            return self.release
        with patch.object(native, "Release", side_effect=existing), patch.object(native, "accept_automation"), \
             patch.object(self.release, "validator", side_effect=AssertionError("must not require validator")), \
             patch.object(self.release, "observe", side_effect=AssertionError("must not observe toolchain")), \
             patch.object(self.release, "verify_completed", side_effect=AssertionError("must not inspect native build")), \
             redirect_stdout(io.StringIO()):
            native.main(["dispatch", "--workspace", str(self.release.root), "--reconcile"])
        self.assertEqual(self.release.state["stages"]["dispatch"][-1]["status"], "invalidated")
        self.assertTrue(self.release.state["stages"]["dispatch"][-1]["reconciliations"])
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)


    def test_nonidentity_manifest_change_during_approval_cannot_be_uploaded(self):
        self.validated(); gh = self.release.github
        path = self.release.own_path(self.release.current("validate")["result"]["manifest"])
        def approve(_prompt):
            manifest = json.loads(path.read_text())
            manifest["dependencies"]["packaging_packages"] = "unexpected modified evidence"
            native.atomic_json(path, manifest)
            return f"APPROVE STAGE {self.release.tag}"
        with redirect_stdout(io.StringIO()), patch("builtins.input", side_effect=approve):
            with self.assertRaisesRegex(RuntimeError, "manifest changed"):
                self.release.delivery_command("stage", self.args, None)
        self.assertEqual(gh.writes, [])


if __name__ == "__main__": unittest.main()
