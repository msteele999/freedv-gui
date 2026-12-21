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

    def get(self, path):
        if path.startswith("releases?"): return [self.release] if self.release else []
        if path.startswith("releases/") and "/assets?" in path: return list(self.records.values())
        if path.startswith("commits/"): return {"sha": self.revision}
        if path.startswith("contents/"):
            return {"encoding": "base64", "content": base64.b64encode(native.ASSEMBLER_RUN_NAME.encode()).decode()}
        if path == "actions/workflows/w2mws-release.yml": return {"id": 77}
        if path.startswith("actions/workflows/w2mws-release.yml/runs?"): return {"workflow_runs": self.runs}
        if path.startswith("actions/runs/"): return next(r for r in self.runs if r["id"] == int(path.rsplit("/", 1)[1]))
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
            run = {"id": 500 + len(self.runs), "workflow_id": 77, "event": "workflow_dispatch", "head_sha": self.revision,
                   "display_title": f"Assemble {args['tag']} | candidate {args['candidate_commit']} | macOS {args['macos_manifest_sha256']}",
                   "repository": {"full_name": native.contract.REPO}, "head_repository": {"full_name": native.contract.REPO},
                   "actor": {"login": "operator"}, "status": "queued", "conclusion": None, "html_url": "https://example.invalid/run"}
            self.runs.append(run)
            if self.dispatch_mode == "duplicate": self.runs.append(dict(run, id=run["id"] + 1))
        if self.dispatch_mode == "fail-after": raise RuntimeError("POST response lost")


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
                owner.github.post_dispatch(json.loads(Path(args[args.index("--input") + 1]).read_text())); return ""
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
        return {"schema": "freedv-local-macos-validation", "schema_version": 4, "status": "passed", "provenance_kind": "local",
                "validation_profile": "w2mws-local-macos-release-v4", "validator": {"sha256": native.VALIDATOR_SHA256},
                "expected_build_commit": report["build_commit"], "expected_release_commit": report["build_commit"], "release_tag": self.tag,
                "release_spec": {"release_type": "stable", "application_version": report["application_version"], "release_number": 27},
                "dmg": {"sha256": report["dmg_sha256"], "expected_sha256": report["dmg_sha256"], "filename": self.dmg.name, "size": self.dmg.stat().st_size},
                "runtime_testing": dict(report, evidence_input={"sha256": native.contract.sha256(runtime)}),
                "ci_artifact_references": {"artifacts": json.loads(refs.read_text())},
                "final_integrity_rechecks_passed": True, "complete_application_inventories_equal": True,
                "built_packaged_binary_hashes_equal": True}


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
            "sha256": hashlib.sha256(b"old contract").hexdigest(), "validator_sha256": native.VALIDATOR_SHA256}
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
                                          opus_archive=None, wxwidgets_archive=None, assembler_ref="reviewed", assembler_revision="c" * 40, reconcile=False)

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
        self.args.reconcile = True; self.command("dispatch")
        self.assertIsNotNone(self.release.current("dispatch"))
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_failed_post_is_ambiguous_and_never_blindly_retried(self):
        self.staged(); self.release.github.dispatch_mode = "fail-before"
        with self.assertRaisesRegex(RuntimeError, "outcome unknown"): self.command("dispatch")
        with self.assertRaisesRegex(RuntimeError, "ambiguous"): self.command("dispatch")
        self.assertEqual(sum(w[0] == "dispatch" for w in self.release.github.writes), 1)

    def test_multiple_matching_runs_are_not_guessed(self):
        self.staged(); self.release.github.dispatch_mode = "duplicate"
        with self.assertRaisesRegex(RuntimeError, "one run identity"): self.command("dispatch")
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
        with self.assertRaisesRegex(RuntimeError, "one run identity"): self.command("dispatch")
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
               "sha256": hashlib.sha256(b"old contract").hexdigest(), "validator_sha256": native.VALIDATOR_SHA256}
        self.release.state["inputs"]["automation"] = old
        identity = dict(old, automation_revision="b" * 40, orchestrator_sha256="c" * 64)
        frozen = copy.deepcopy(self.release.state["inputs"])
        def historical(command): return b"old script" if command[-1].endswith(native.SCRIPT) else b"old contract"
        with patch.object(native, "automation_identity", return_value=identity), patch.object(native.subprocess, "check_output", side_effect=historical):
            with self.assertRaisesRegex(RuntimeError, "explicit reviewed"): native.accept_automation(self.release)
            native.accept_automation(self.release, identity["automation_revision"])
        self.assertEqual(self.release.state["inputs"], frozen)
        self.assertEqual(self.release.state["active_automation"], identity)
        self.assertEqual(len(self.release.state["automation_history"]), 1)
        self.assertIsNotNone(self.release.current("attest"))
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


if __name__ == "__main__": unittest.main()
