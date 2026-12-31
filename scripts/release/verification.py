"""Shared W2MWS CI release policy and read-only preflight.

Only metadata, JSON reference records and installer headers are inspected. No
installer or artifact code is executed. The native validator remains separate.
"""
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import zipfile

REPO = "msteele999/freedv-gui"
MODULE_PATH = "scripts/release/verification.py"
safe_version = r"[A-Za-z0-9][A-Za-z0-9._+-]*"
patterns = {
    "windows": re.compile(rf"FreeDV-{safe_version}-windows-(x86_64|aarch64|arm64)\.exe"),
    "linux": re.compile(rf"FreeDV-W2MWS-{safe_version}-(x86_64|aarch64|arm64)\.AppImage"),
    "macos": re.compile(rf"FreeDV-{safe_version}\.dmg"),
}

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def same_source(actual, expected):
    require(re.fullmatch(r"[0-9a-f]{40}", expected) and actual == expected,
            "Artifact build source differs from the fixed release candidate")

def validate_dual_mode_jobs(platform, jobs):
    records = []
    def passed(prefix, tokens=(), steps=()):
        matches = [j for j in jobs if (j["name"] == prefix or j["name"].startswith(prefix + " (") or
                    j["name"].startswith(prefix + " / ")) and
                   all(re.search(r"(?<![A-Za-z0-9_-])" + re.escape(token) + r"(?![A-Za-z0-9_-])", j["name"])
                       for token in tokens)]
        require(len(matches) == 1, f"Missing/ambiguous required verification job: {prefix} {tokens}")
        j = matches[0]
        require(j["status"] == "completed" and j["conclusion"] == "success", f"Required verification failed/skipped: {j['name']}")
        for step in steps:
            require(any(s["name"] == step and s["status"] == "completed" and s["conclusion"] == "success"
                        for s in j["steps"]), f"Required verification step failed/skipped: {step}")
        records.append({k: j[k] for k in ("id", "name", "status", "conclusion")})
        records[-1]["run_attempt"] = j.get("run_attempt")
    if platform == "windows":
        for prefix in ("test", "test-radev2"):
            for arch in ("x86_64", "aarch64"):
                passed(prefix, (arch,), ("Test RADE", "Test RADE Loss", "Test RADE Reporting"))
        for prefix in ("test-sanitizer", "test-radev2-sanitizer"):
            for san, arch in (("UBSAN", "x86_64"), ("UBSAN", "aarch64"), ("ASAN", "x86_64")):
                passed(prefix, (san, arch), ("Test RADE", "Test RADE Loss", "Test RADE Reporting", "Check for sanitizer errors"))
        for variant, arch in (("plain", "x86_64"), ("plain", "aarch64"), ("UBSAN", "x86_64"),
                              ("UBSAN", "aarch64"), ("ASAN", "x86_64")):
            passed("unit-tests", (variant, arch), (f"Run unit tests ({variant})",))
        passed("gui-tests", (), ("Run GUI tests",))
    elif platform == "linux":
        for os_name in ("ubuntu-22.04", "ubuntu-24.04", "ubuntu-26.04", "ubuntu-22.04-arm", "ubuntu-24.04-arm", "ubuntu-26.04-arm"):
            # GUI tests are enabled only on Ubuntu 26.04 x86_64 with native audio.
            steps = ("Execute unit tests",) + (("Execute GUI tests",) if os_name == "ubuntu-26.04" else ())
            passed("test-application", (os_name, "WITH_ASAN=0", "USE_NATIVE_AUDIO=1"), steps)
            passed("test-application", (os_name, "WITH_ASAN=0", "USE_NATIVE_AUDIO=0"))
            for mode in ("RADEV1", "RADEV2"):
                passed("test-appimage-ubuntu", (os_name, mode), ("Sanity check RADE",))
        for os_name in ("ubuntu-26.04", "ubuntu-26.04-arm"):
            for san in ("WITH_ASAN=1", "WITH_UBSAN=1", "WITH_TSAN=1", "WITH_RTSAN=1"):
                steps = ("Execute unit tests",) + (("Execute GUI tests",) if os_name == "ubuntu-26.04" else ())
                passed("test-application", (os_name, san, "USE_NATIVE_AUDIO=1"), steps)
        for fedora in ("42", "43"):
            for mode in ("RADEV1", "RADEV2"):
                passed("test-appimage-fedora", (fedora, mode), ("Sanity check RADE",))
        passed("coverage", (), ("Execute unit and GUI tests",))
        passed("lint")
    else:
        raise RuntimeError("Unsupported dual-mode CI platform")
    return records

def validate_profile_jobs(platform, jobs, profile="historical"):
    """Extend, never replace, the frozen dual-waveform verification matrix."""
    reference_revision(profile)
    records = validate_dual_mode_jobs(platform, jobs)
    if platform == "linux" and profile == "production-v6":
        steps = ("System with GTK, chosen automatically",
                 "System with GTK, bundled GTK chosen with FREEDV_APPIMAGE_GTK",
                 "System without GTK, chosen automatically")
        for os_name in ("ubuntu-24.04", "ubuntu-24.04-arm"):
            name = f"check-appimage-gtk ({os_name})"
            matches = [job for job in jobs if job["name"] == name]
            require(len(matches) == 1, f"Missing/ambiguous required verification job: {name}")
            job = matches[0]
            require(job["status"] == "completed" and job["conclusion"] == "success",
                    f"Required verification failed/skipped: {name}")
            for step in steps:
                require(any(s["name"] == step and s["status"] == "completed" and s["conclusion"] == "success"
                            for s in job["steps"]), f"Required verification step failed/skipped: {step}")
            records.append({key: job[key] for key in ("id", "name", "status", "conclusion")})
            records[-1]["run_attempt"] = job.get("run_attempt")
    return records


def validate_artifact(artifact, run):
    require(artifact.get("expired") is False, f"Expired artifact {artifact['id']}")
    expiry = datetime.fromisoformat(artifact["expires_at"].replace("Z", "+00:00"))
    require(expiry > datetime.now(timezone.utc), f"Artifact {artifact['id']} has expired")
    require(artifact["size_in_bytes"] > 0, f"Empty artifact {artifact['id']}")
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", artifact.get("digest") or ""),
            f"Missing SHA-256 digest for artifact {artifact['id']}")
    source = artifact["workflow_run"]
    require(source["id"] == run["id"] and
            source["repository_id"] == run["repository"]["id"] and
            source["head_repository_id"] == run["repository"]["id"] and
            source["head_sha"] == run["head_sha"],
            f"Artifact {artifact['id']} has inconsistent run provenance")

def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def check_hash(path, expected, label):
    require(re.fullmatch(r"[0-9a-f]{64}", expected or "") and sha256(path) == expected,
            f"{label} SHA256 mismatch")

def validate_installer(path, slot):
    require(path.is_file() and path.stat().st_size > 0, f"Empty installer: {path.name}")
    with path.open("rb") as stream:
        header = stream.read(64)
        if slot.startswith("windows-"):
            # NSIS's bootstrap PE need not match the installed application's
            # architecture; the architecture is selected by artifact name.
            require(header[:2] == b"MZ" and len(header) == 64,
                    f"Not a Windows installer: {path.name}")
            pe_offset = struct.unpack_from("<I", header, 60)[0]
            stream.seek(pe_offset)
            require(stream.read(4) == b"PE\0\0", f"Invalid PE: {path.name}")
        elif slot.startswith("linux-"):
            require(header[:5] == b"\x7fELF\x02" and header[5:6] == b"\x01"
                    and header[8:11] in (b"AI\x01", b"AI\x02"),
                    f"Not a 64-bit AppImage: {path.name}")
            machine = struct.unpack_from("<H", header, 18)[0]
            require(machine == (62 if slot.endswith("x86_64") else 183),
                    f"AppImage architecture mismatch: {path.name}")
        else:
            require(path.stat().st_size >= 512, f"Truncated DMG: {path.name}")
            stream.seek(-512, os.SEEK_END)
            require(stream.read(4) == b"koly", f"Invalid UDIF DMG: {path.name}")

def require_inventory(chosen, expected):
    require(set(chosen) == set(expected), "Incomplete or unexpected installer inventory")
    require(len({item["id"] for item in chosen.values()}) == len(chosen), "Duplicate installer IDs")
    require(len({item["name"] for item in chosen.values()}) == len(chosen), "Duplicate installer names")

def production_slot(platform, name):
    if not name.startswith("FreeDV-") or not name.endswith((".exe", ".AppImage", ".dmg")):
        return None
    match = patterns[platform].fullmatch(name)
    require(match is not None, f"Unexpected production installer: {name!r}")
    if platform == "macos":
        return "macos"
    return platform + "-" + ("arm64" if match[1] in ("aarch64", "arm64") else "x86_64")

def validate_run_identity(run, platform, run_id, workflow, candidate, api):
    require(str(run["id"]) == run_id, f"Wrong {platform} run returned")
    require(run["repository"]["full_name"] == REPO, f"Wrong {platform} repository")
    require(run["head_repository"]["full_name"] == REPO, f"Fork source in {platform} run")
    allowed = (workflow,) if isinstance(workflow, str) else workflow
    require(run["path"] in {f".github/workflows/{name}" for name in allowed},
            f"Wrong workflow for {platform} run {run_id}")
    same_source(run["head_sha"], candidate)
    producer = run["path"].rsplit("/", 1)[-1]
    expected = api(f"actions/workflows/{producer}")
    require(run["workflow_id"] == expected["id"] and
            run["path"] == f".github/workflows/{producer}",
            f"Wrong workflow for {platform} run {run_id}")
    require(run["status"] == "completed", f"{platform} run is not complete")

def validate_ci_run(platform, run_id, workflow, candidate, api, list_all, profile="historical"):
    require(platform in ("windows", "linux"), "Unsupported dual-mode CI platform")
    run = api(f"actions/runs/{run_id}")
    validate_run_identity(run, platform, run_id, workflow, candidate, api)
    require(run["conclusion"] == "success", f"{platform} run did not succeed")
    jobs = list_all(f"actions/runs/{run_id}/jobs?filter=latest", "jobs")
    return run, validate_profile_jobs(platform, jobs, profile)


def collect(artifact, run, slot, downloads, assets, payload_name=None, *, api, download_payload=None):
    # Read fresh metadata immediately before downloading, not just the list.
    current = api(f"actions/artifacts/{artifact['id']}")
    validate_artifact(current, run)
    require(all(current[key] == artifact[key] for key in
                ("name", "digest", "size_in_bytes")), "Artifact changed during validation")
    download = downloads / str(artifact["id"])
    with download.open("xb") as output:
        if download_payload is None:
            subprocess.run([
                "gh", "api", "--hostname", "github.com",
                f"repos/{REPO}/actions/artifacts/{artifact['id']}/zip",
            ], stdout=output, check=True)
        else:
            download_payload(current, output)
    require(download.stat().st_size == artifact["size_in_bytes"],
            f"Download size mismatch: {artifact['name']}")
    check_hash(download, artifact["digest"].removeprefix("sha256:"), "Downloaded CI artifact")

    payload_name = payload_name or artifact["name"]
    target = assets / payload_name
    # archive:false uploads can be raw installers even though the API
    # endpoint ends in /zip. Older uploads really are ZIP containers.
    with download.open("rb") as stream:
        is_zip_container = stream.read(4) in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
    if is_zip_container:
        with zipfile.ZipFile(download) as archive:
            members = archive.infolist()
            require(len(members) == 1, f"Expected one ZIP payload: {artifact['name']}")
            member = members[0]
            member_path = PurePosixPath(member.filename)
            require(not member.is_dir() and member.file_size > 0 and
                    not member_path.is_absolute() and ".." not in member_path.parts and
                    "\\" not in member.filename and
                    member_path.name == payload_name and
                    not stat.S_ISLNK(member.external_attr >> 16),
                    f"Unexpected ZIP payload: {member.filename!r}")
            require(archive.testzip() is None, f"ZIP CRC failure: {artifact['name']}")
            # Do not extract archive paths or publish the ZIP as an installer.
            with archive.open(member) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
            require(target.stat().st_size == member.file_size,
                    f"ZIP payload size mismatch: {target.name}")
            # Preserve Unix permission bits carried by ZIP payloads.
            mode = stat.S_IMODE(member.external_attr >> 16)
            if member.create_system == 3 and mode:
                target.chmod(mode & 0o777)
    else:
        with download.open("rb") as source, target.open("xb") as output:
            shutil.copyfileobj(source, output)
    # Raw artifact downloads carry no Unix mode metadata. Ensure an
    # AppImage is executable without altering existing executable modes.
    if slot.startswith("linux-") and not (target.stat().st_mode & 0o111):
        target.chmod(stat.S_IMODE(target.stat().st_mode) | 0o111)
    if slot != "manifest":
        validate_installer(target, slot)
    return target

def release_profile(tag):
    old = re.fullmatch(r"v3\.0-dev-W2MWS\.([0-9]+)", tag)
    if old and int(old[1]) <= 26:
        return "historical"
    if tag == "v3.0.0-W2MWS.27":
        return "production"
    if tag == "v3.0.1-W2MWS.28":
        return "production-v6"
    raise RuntimeError("Unsupported release identity/profile")


def reference_revision(profile):
    require(profile in ("historical", "production", "production-v6"), "Unknown dependency profile")
    return ("28d4483acf7e4926a198b55d4efe1727d1b8dec5" if profile == "historical"
            else "9d7a950dd6139d3a054a57a98aa19fae52471f6c")


def reporter_recipe(candidate, api):
    """Bind test-server declarations, without claiming a populated native server."""
    import base64
    path = "test/gui/freedvtest/reporter.py"
    data = api(f"contents/{path}?ref={candidate}")
    require(data.get("encoding") == "base64", "Missing Reporter test-server recipe")
    raw = base64.b64decode("".join(data["content"].split()), validate=True)
    require(re.search(r'^SERVER_COMMIT = "d4f77fb0a125425d7fcd8d592ac2c4764e87f511"$',
                      raw.decode("utf-8"), re.MULTILINE) and
            re.search(r'^SERVER_REPOSITORY = "https://bitbucket\.org/tmiw/freedv-reporter\.git"$',
                      raw.decode("utf-8"), re.MULTILINE) and
            re.search(r'^PROTOCOL_VERSION = 2$', raw.decode("utf-8"), re.MULTILINE),
            "Wrong Reporter test-server pin/repository/protocol")
    require(data.get("sha") == hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
            "Reporter test-server recipe blob mismatch")
    return {"repository": "https://bitbucket.org/tmiw/freedv-reporter.git",
            "commit": "d4f77fb0a125425d7fcd8d592ac2c4764e87f511",
            "scope": "test-only recipe declaration; not a native build dependency",
            "path": path, "git_blob": data["sha"], "sha256": hashlib.sha256(raw).hexdigest()}


def validate_reference(record, mode, candidate, profile="historical"):
    require(record["mode"] == mode and record["source_commit"] == candidate and
            record["rade_c_commit"] == reference_revision(profile) and
            record["radae_commit"] == "b9abf772ea1ba5c7763904d3492520ac45770420" and
            record["opus_archive"] == "https://downloads.xiph.org/releases/opus/opus-1.6.1.tar.gz" and
            record["opus_archive_hash"] == "SHA256=6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1" and
            record["corpus_sha256"] == "88cad4597e0b3be99d70ffd216e4f0c0b83fe353017dad369893068260f1fc5a" and
            record["reference_flags"] == (["--v2"] if mode == "RADEV2" else []) and
            record["input"] == "16000 Hz mono signed 16-bit PCM" and
            record["clip_start"] == 100 and record["clip_end"] == 300,
            "Mode-bound reference declarations differ from the approved recipe")
    baseline = Decimal(str(record["baseline"]))
    require(baseline.is_finite() and baseline > 0, "Invalid mode-bound reference value")


def select_installers(platform, artifacts, run):
    """Select production artifacts only; references and diagnostics stay separate."""
    chosen = {}
    for artifact in artifacts:
        slot = production_slot(platform, artifact["name"])
        if slot is None:
            continue
        require(slot not in chosen, f"Duplicate production artifact for {slot}")
        validate_artifact(artifact, run)
        chosen[slot] = artifact
    return chosen


def reference_artifact(artifacts, mode):
    matches = [a for a in artifacts if a["name"] == "reference-" + mode]
    require(len(matches) == 1, "Missing/duplicate mode-bound reference evidence")
    return matches[0]


def read_json(path):
    # Same duplicate-key rejection as the existing assembler.
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate JSON key: {key}")
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)


def historical_metadata(candidate, windows_run_id, linux_run_id, *, api, list_all, profile="historical"):
    """Historical inspection only. Never downloads or attests payload bytes."""
    reference_revision(profile)  # Reject unknown profiles even during metadata-only inspection.
    same_source(candidate, candidate)
    specs = (("windows", str(windows_run_id), "cmake-windows.yml"),
             ("linux", str(linux_run_id), "cmake-linux.yml"))
    require(all(re.fullmatch(r"[1-9][0-9]*", value) for _, value, _ in specs), "Run IDs must be positive decimal integers")
    require(len({value for _, value, _ in specs}) == 2, "Duplicate workflow run IDs")
    reporter = reporter_recipe(candidate, api) if profile == "production-v6" else None
    runs, verification, chosen, references = {}, {}, {}, {}
    for platform, run_id, workflow in specs:
        runs[platform], verification[platform] = validate_ci_run(platform, run_id, workflow, candidate, api, list_all, profile=profile)
        artifacts = list_all(f"actions/runs/{run_id}/artifacts", "artifacts")
        chosen.update(select_installers(platform, artifacts, runs[platform]))
        references[platform] = {mode: reference_artifact(artifacts, mode) for mode in ("RADEV1", "RADEV2")}
    require_inventory(chosen, {"windows-x86_64", "windows-arm64", "linux-x86_64", "linux-arm64"})
    for platform, run_id, workflow in specs:
        current, _ = validate_ci_run(platform, run_id, workflow, candidate, api, list_all, profile=profile)
        require(all(current[k] == runs[platform][k] for k in ("id", "head_sha", "run_attempt", "workflow_id", "path")), "CI run changed during inspection")
    for artifact in list(chosen.values()) + [a for modes in references.values() for a in modes.values()]:
        run = next(run for run in runs.values() if run["id"] == artifact["workflow_run"]["id"])
        validate_artifact(artifact, run)
        current = api(f"actions/artifacts/{artifact['id']}")
        validate_artifact(current, run)
        require(all(current[k] == artifact[k] for k in ("name", "digest", "size_in_bytes")), "Artifact changed during inspection")
    return {"schema": "w2mws-historical-ci-metadata", "schema_version": 1,
            **({"reporter_test_server": reporter} if reporter else {}),
            "mode": "historical_metadata", "status": "passed", "payload_verification": "not_performed",
            "production_eligible": False, "repository": REPO, "candidate_commit": candidate,
            "ci_runs": {p: {k: run[k] for k in ("id", "head_sha", "run_attempt", "workflow_id", "path")} for p, run in runs.items()},
            "verification": verification, "installer_metadata": chosen, "reference_metadata": references}


def preflight(candidate, windows_run_id, linux_run_id, *, api, list_all, download_payload=None, profile="historical"):
    """Read-only remote checks; downloads use disposable local temporary files.

    Verifies all four CI installers and both modes' reference artifacts per
    platform. Does not check the release tag or macOS evidence, stage assets,
    dispatch workflows or execute any downloaded payload.
    """
    reference_revision(profile)  # Reject unknown profiles even during metadata-only inspection.
    same_source(candidate, candidate)
    specs = (("windows", str(windows_run_id), "cmake-windows.yml"),
             ("linux", str(linux_run_id), "cmake-linux.yml"))
    require(all(re.fullmatch(r"[1-9][0-9]*", run_id) for _, run_id, _ in specs),
            "Run IDs must be positive decimal integers")
    require(len({run_id for _, run_id, _ in specs}) == 2, "Duplicate workflow run IDs")
    reporter = reporter_recipe(candidate, api) if profile == "production-v6" else None
    runs, verification, chosen, references = {}, {}, {}, {}
    for platform, run_id, workflow in specs:
        runs[platform], verification[platform] = validate_ci_run(platform, run_id, workflow, candidate, api, list_all, profile=profile)
        artifacts = list_all(f"actions/runs/{run_id}/artifacts", "artifacts")
        chosen.update(select_installers(platform, artifacts, runs[platform]))
        references[platform] = {mode: reference_artifact(artifacts, mode) for mode in ("RADEV1", "RADEV2")}
    slots = {"windows-x86_64", "windows-arm64", "linux-x86_64", "linux-arm64"}
    require_inventory(chosen, slots)
    installers, evidence = {}, {}
    with tempfile.TemporaryDirectory(prefix="w2mws-ci-preflight-") as directory:
        root = Path(directory)
        downloads = root / "downloads"
        downloads.mkdir()
        for slot, artifact in chosen.items():
            folder = root / slot
            folder.mkdir()
            run = runs[slot.split("-", 1)[0]]
            payload = collect(artifact, run, slot, downloads, folder, api=api, download_payload=download_payload)
            installers[slot] = {"artifact_id": artifact["id"], "artifact_digest": artifact["digest"],
                                "filename": payload.name, "sha256": sha256(payload)}
        for platform, modes in references.items():
            evidence[platform] = {}
            for mode, artifact in modes.items():
                validate_artifact(artifact, runs[platform])
                folder = root / f"reference-{platform}-{mode}"
                folder.mkdir()
                path = collect(artifact, runs[platform], "manifest", downloads, folder, "baseline-evidence.json",
                               api=api, download_payload=download_payload)
                record = read_json(path)
                validate_reference(record, mode, candidate, profile)
                evidence[platform][mode] = {"artifact_id": artifact["id"], "artifact_digest": artifact["digest"],
                                            "payload_sha256": sha256(path), "evidence": record}
        # Retain the assembler's after-download run/attempt and artifact rechecks.
        for platform, run_id, workflow in specs:
            current, _ = validate_ci_run(platform, run_id, workflow, candidate, api, list_all, profile=profile)
            require(all(current[k] == runs[platform][k] for k in ("id", "head_sha", "run_attempt", "workflow_id", "path")),
                    "CI run changed after validation")
        for artifact in list(chosen.values()) + [a for modes in references.values() for a in modes.values()]:
            run = next(run for run in runs.values() if run["id"] == artifact["workflow_run"]["id"])
            current = api(f"actions/artifacts/{artifact['id']}")
            validate_artifact(current, run)
            require(all(current[k] == artifact[k] for k in ("name", "digest", "size_in_bytes")),
                    "Artifact changed after validation")
    return {"schema": "w2mws-ci-release-preflight", "schema_version": 1, "status": "passed",
            **({"reporter_test_server": reporter} if reporter else {}),
            "repository": REPO, "candidate_commit": candidate,
            "scope": "Windows/Linux CI only; release tag and native macOS validation remain required",
            "ci_artifact_references": {platform: {"run_id": run_id,
                "x86_64_artifact_id": str(chosen[platform + "-x86_64"]["id"]),
                "arm64_artifact_id": str(chosen[platform + "-arm64"]["id"])} for platform, run_id, _ in specs},
            "ci_runs": {platform: {key: run[key] for key in
                ("id", "head_sha", "run_attempt", "workflow_id", "path")} for platform, run in runs.items()},
            "verification": verification, "installers": installers, "reference_evidence": evidence}


def trusted_local_contract(revision):
    """Bind this reviewed local automation checkout independently of candidate."""
    require(re.fullmatch(r"[0-9a-f]{40}", revision), "Supply full trusted automation revision")
    checkout = Path(__file__).resolve().parents[2]
    source = subprocess.check_output(["git", "-C", str(checkout), "show", f"{revision}:{MODULE_PATH}"])
    require(source == Path(__file__).read_bytes(), "Local verification module differs from trusted automation revision")
    blob = hashlib.sha1(b"blob " + str(len(source)).encode() + b"\0" + source).hexdigest()
    return {"automation_revision": revision, "path": MODULE_PATH, "git_blob": blob,
            "sha256": hashlib.sha256(source).hexdigest()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True, help="Full application candidate commit")
    parser.add_argument("--tag", required=True, help="Reviewed release tag selecting the exact historical/production contract")
    parser.add_argument("--windows-run-id", required=True)
    parser.add_argument("--linux-run-id", required=True)
    parser.add_argument("--automation-revision", required=True, help="Full reviewed automation commit; separate from candidate")
    parser.add_argument("--output", type=Path, help="NEW JSON report; default stdout")
    args = parser.parse_args(argv)
    identity = trusted_local_contract(args.automation_revision)

    def api(path):
        return json.loads(subprocess.check_output([
            "gh", "api", "--hostname", "github.com", "-H", "Accept: application/vnd.github+json",
            "-H", "X-GitHub-Api-Version: 2022-11-28", f"repos/{REPO}/{path}"], text=True))

    def list_all(path, key):
        result, page = [], 1
        while True:
            separator = "&" if "?" in path else "?"
            data = api(f"{path}{separator}per_page=100&page={page}")
            result.extend(data[key])
            if len(data[key]) < 100:
                return result
            page += 1

    profile = release_profile(args.tag)
    import base64
    source = api(f"contents/CMakeLists.txt?ref={args.candidate}")
    require(source.get("encoding") == "base64", "Missing candidate source identity")
    text = base64.b64decode("".join(source["content"].split()), validate=True).decode("utf-8")
    number = args.tag.rsplit(".", 1)[1]
    version = "3.0.1" if profile == "production-v6" else "3.0.0"
    require(re.search(r"set\(W2MWS_RELEASE_NUMBER " + number + r"\)", text) and
            re.search(r"set\(PROJECT_VERSION " + re.escape(version) + r"\)", text),
            "Candidate source identity differs from the selected release profile")
    report = preflight(args.candidate, args.windows_run_id, args.linux_run_id, api=api, list_all=list_all, profile=profile)
    report["verification_contract"] = identity
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
