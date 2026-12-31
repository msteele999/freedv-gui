"""Execute the real CI scope scripts with a fake gh; no network or applications.

Requires bash and jq, both provided by the lightweight Ubuntu workflow.
"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
PLATFORMS = ("windows", "linux")
RELEASE_TEST = "test/release/test_w2mws_release.py"
RELEASE_WORKFLOW = ".github/workflows/w2mws-release.yml"
RELEASE_FILES = (
    "scripts/release/native_macos_release.py", "test/release/test_native_macos_release.py", "test/release/test_native_release_delivery.py", "scripts/release/NATIVE_MACOS.md", "docs/RELEASING.md",
    "scripts/release/verification.py", "test/release/test_verification_contract.py", "test/release/test_release_v6.py",
    "test/release/fixtures/original_verification.py", "test/release/fixtures/native_v4_manifest.json",
    RELEASE_TEST, RELEASE_WORKFLOW, "test/release/test_ci_scope.py",
    ".github/workflows/release-infrastructure-tests.yml",
    ".github/workflows/release-radev2.yml",
    ".github/workflows/cmake-macos-intel-fallback.yml",
    ".github/workflows/update-release-statistics.yml", "scripts/release_stats.py",
    "RELEASE-STATISTICS.md",
    "docs/release-stats/downloads-by-platform.svg", "docs/release-stats/downloads-by-release.svg",
    "docs/release-stats/history.csv", "docs/release-stats/latest.json",
    "docs/release-stats/popular-pages-latest.json", "docs/release-stats/referrers-latest.json",
    "docs/release-stats/repository-history.csv", "docs/release-stats/traffic-daily.csv",
    "docs/release-stats/traffic-trend.svg",
)


def scope_script(platform):
    source = (REPO / f".github/workflows/cmake-{platform}.yml").read_text()
    block = source.split("      run: |\n", 1)[1]
    lines = []
    for line in block.splitlines():
        if line.strip() and not line.startswith("          "):
            break
        lines.append(line[10:] if line.startswith("          ") else "")
    return "\n".join(lines) + "\n"


def changed(name, previous=None):
    value = {"filename": name, "status": "renamed" if previous is not None else "modified"}
    if previous is not None:
        value["previous_filename"] = previous
    return value


def comparison(files):
    return {"status": "ahead", "ahead_by": 1, "behind_by": 0, "files": files}


FAKE_GH = r'''import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with open(os.environ["MOCK_CALLS"], "a") as stream:
    stream.write(json.dumps(args) + "\n")
config = json.loads(Path(os.environ["MOCK_CONFIG"]).read_text())
if any("/compare/" in arg for arg in args):
    if "raw" in config:
        sys.stdout.write(config["raw"])
    else:
        print(json.dumps(config["comparison"]))
    sys.exit(config.get("compare_exit", 0))
if any("/jobs?" in arg for arg in args):
    print(json.dumps([{"jobs": config.get("jobs", [])}]))
    sys.exit(config.get("history_exit", 0))
if any("/actions/runs?" in arg for arg in args):
    if config.get("history_exit", 0):
        sys.exit(config["history_exit"])
    if "--slurp" in args:
        print("123")
    else:
        print("true" if config.get("upstream_success") else "false")
    sys.exit(0)
raise SystemExit("Unexpected gh invocation: " + repr(args))
'''


@unittest.skipUnless(shutil.which("bash") and shutil.which("jq") and os.name == "posix",
                     "Scope execution requires POSIX bash and jq")
class ScopeExecution(unittest.TestCase):
    def run_scope(self, platform, files=None, *, payload=None, tier="full", event="push",
                  action="", repository="msteele999/freedv-gui", **config):
        with tempfile.TemporaryDirectory(prefix="freedv-scope-test-") as name:
            root = Path(name)
            gh = root / "gh"
            gh.write_text("#!" + sys.executable + "\n" + FAKE_GH)
            gh.chmod(0o700)
            fixture = root / "fixture.json"
            fixture.write_text(json.dumps(dict(config, comparison=payload if payload is not None
                                              else comparison(files or []))))
            output = root / "outputs"
            calls = root / "calls"
            script = root / "scope.sh"
            script.write_text(scope_script(platform))
            environment = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                               TIER=tier, EVENT=event, ACTION=action, REPO=repository,
                               BEFORE="a" * 40, AFTER="b" * 40, WORKFLOW=f"Build FreeDV ({platform})",
                               WORKFLOW_FILE=f".github/workflows/cmake-{platform}.yml",
                               GITHUB_OUTPUT=str(output), MOCK_CONFIG=str(fixture), MOCK_CALLS=str(calls),
                               GH_TOKEN="unused-test-token")
            result = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", str(script)],
                                    env=environment, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            recorded = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
            return output.read_text().strip(), recorded

    def assert_scope(self, files, expected, **options):
        for platform in PLATFORMS:
            with self.subTest(platform=platform, files=files, options=options):
                actual, _ = self.run_scope(platform, files, **options)
                self.assertEqual(actual, "tier=" + expected)

    def test_each_exact_release_filename(self):
        for name in RELEASE_FILES:
            self.assert_scope([changed(name)], "none")

    def test_added_and_removed_release_files(self):
        for status in ("added", "removed"):
            self.assert_scope([{"filename": RELEASE_TEST, "status": status}], "none")

    def test_original_26_assembler_correction(self):
        self.assert_scope([changed(RELEASE_WORKFLOW), changed(RELEASE_TEST)], "none")

    def test_mixed_application_changes_run(self):
        self.assert_scope([changed(RELEASE_TEST), changed("src/main.cpp")], "full")

    def test_unknown_near_matches_run(self):
        for name in ("test/release/other.py", RELEASE_TEST + ".bak", RELEASE_WORKFLOW + ".bak",
                     "scripts/release/new_tool.py", "docs/release-stats/unreviewed.json",
                     ".github/workflows/new-release.yml"):
            self.assert_scope([changed(name)], "full")

    def test_platform_workflow_changes_run(self):
        for name in (".github/workflows/cmake-linux.yml", ".github/workflows/cmake-windows.yml"):
            self.assert_scope([changed(name), changed(RELEASE_TEST)], "full")

    def test_release_to_release_rename(self):
        self.assert_scope([changed(RELEASE_TEST, "test/release/test_ci_scope.py")], "none")

    def test_application_renamed_to_release_runs(self):
        self.assert_scope([changed(RELEASE_TEST, "src/main.cpp")], "full")

    def test_release_renamed_to_application_runs(self):
        self.assert_scope([changed("src/main.cpp", RELEASE_TEST)], "full")

    def test_rename_without_old_filename_runs(self):
        self.assert_scope([], "full", payload=comparison([{"filename": RELEASE_TEST, "status": "renamed"}]))

    def test_malformed_old_filename_runs(self):
        for old in (None, "", 7, "src/main.cpp\n" + RELEASE_TEST):
            value = {"filename": RELEASE_TEST, "status": "renamed", "previous_filename": old}
            self.assert_scope([], "full", payload=comparison([value]))

    def test_missing_or_unknown_file_fields_run(self):
        for value in ({"filename": RELEASE_TEST}, {"status": "modified"},
                      {"filename": RELEASE_TEST, "status": "copied"},
                      {"filename": RELEASE_TEST, "status": "modified", "previous_filename": "src/main.cpp"}):
            self.assert_scope([], "full", payload=comparison([value]))

    def test_invalid_filenames_run(self):
        for name in (None, "", 1, RELEASE_TEST + "\n", RELEASE_TEST + "\r", RELEASE_TEST + "\0"):
            self.assert_scope([], "full", payload=comparison([changed(name)]))

    def test_incomplete_or_divergent_comparisons_run(self):
        for data in ({}, [], "invalid", comparison([]), comparison([changed(RELEASE_TEST)] * 300),
                     dict(comparison([changed(RELEASE_TEST)]), files=None),
                     dict(comparison([changed(RELEASE_TEST)]), status="diverged", behind_by=1),
                     dict(comparison([changed(RELEASE_TEST)]), ahead_by="1")):
            self.assert_scope([], "full", payload=data)

    def test_api_failure_even_with_valid_output_runs(self):
        self.assert_scope([changed(RELEASE_TEST)], "full", compare_exit=1)

    def test_invalid_json_runs(self):
        for text in ("", "not json", '{"files":'):
            self.assert_scope([], "full", raw=text)

    def test_manual_dispatch_never_skips_or_queries(self):
        for platform in PLATFORMS:
            for tier in ("full", "pr"):
                actual, calls = self.run_scope(platform, [changed(RELEASE_TEST)], tier=tier,
                                               event="workflow_dispatch", action="synchronize")
                self.assertEqual(actual, "tier=" + tier)
                self.assertEqual(calls, [])

    def test_existing_none_tier_is_preserved(self):
        for platform in PLATFORMS:
            actual, calls = self.run_scope(platform, [changed("src/main.cpp")], tier="none")
            self.assertEqual(actual, "tier=none")
            self.assertEqual(calls, [])

    def test_pr_synchronize_release_only(self):
        self.assert_scope([changed(RELEASE_TEST)], "none", event="pull_request", action="synchronize", tier="pr")

    def test_pr_open_and_full_ci_label_do_not_skip(self):
        for action in ("opened", "labeled"):
            self.assert_scope([changed(RELEASE_TEST)], "full", event="pull_request", action=action)

    def test_embedded_notes_require_full_verification_for_all_statuses_and_renames(self):
        for status in ("added", "modified", "removed"):
            self.assert_scope([{"filename": "docs/RELEASE_NOTES.md", "status": status}], "full", tier="pr")
        for new, old in (("README.md", "docs/RELEASE_NOTES.md"), ("docs/RELEASE_NOTES.md", "README.md"),
                         (RELEASE_WORKFLOW, "docs/RELEASE_NOTES.md"), ("docs/RELEASE_NOTES.md", RELEASE_WORKFLOW)):
            self.assert_scope([changed(new, old)], "full", tier="pr")
        for action in ("opened", "reopened", "synchronize"):
            self.assert_scope([changed("docs/RELEASE_NOTES.md")], "full", event="pull_request", action=action, tier="pr")

    def test_new_pull_requests_keep_the_existing_tier_unless_notes_require_full(self):
        for action in ("opened", "reopened"):
            self.assert_scope([changed(RELEASE_TEST)], "pr", event="pull_request", action=action, tier="pr")

    def test_unknown_pull_request_comparison_fails_open_to_full_verification(self):
        self.assert_scope([], "full", event="pull_request", action="synchronize", tier="pr", payload={})
        self.assert_scope([changed("docs/RELEASE_NOTES.md")], "full", event="pull_request", action="opened", tier="pr", compare_exit=1)

    def test_mixed_change_keeps_pr_tier(self):
        self.assert_scope([changed(RELEASE_TEST), changed("src/main.cpp")], "pr", tier="pr")

    def test_upstream_has_no_release_exemptions(self):
        self.assert_scope([changed(RELEASE_TEST)], "full", event="pull_request", action="synchronize",
                          repository="drowe67/freedv-gui", upstream_success=True)

    def test_upstream_push_not_reclassified(self):
        for platform in PLATFORMS:
            actual, calls = self.run_scope(platform, [changed("README.md")], repository="drowe67/freedv-gui")
            self.assertEqual(actual, "tier=full")
            self.assertEqual(calls, [])

    def test_upstream_documentation_requires_preceding_success(self):
        for success, expected in ((True, "none"), (False, "full")):
            self.assert_scope([changed("README.md")], expected, event="pull_request", action="synchronize",
                              repository="drowe67/freedv-gui", upstream_success=success)

    def test_documentation_does_not_bypass_application_verification(self):
        self.assert_scope([changed("README.md")], "full", jobs=[{"name": "scope", "status": "completed", "conclusion": "success"}])
        self.assert_scope([changed("README.md")], "full", history_exit=1)

    def test_complete_preceding_application_verification(self):
        groups = {"windows": "build-unit-tests unit-tests gui-tests test test-radev2 build-pgo-inst build-sanitizer collect-pgo-profile build-pgo-use-profile test-sanitizer test-radev2-sanitizer",
                  "linux": "lint build-appimage test-application coverage test-appimage-fedora test-appimage-ubuntu"}
        for platform in PLATFORMS:
            jobs = [{"name": group, "status": "completed", "conclusion": "success"}
                    for group in groups[platform].split()]
            actual, _ = self.run_scope(platform, [changed("README.md")], jobs=jobs)
            self.assertEqual(actual, "tier=none")
            jobs[0]["conclusion"] = "failure"
            actual, _ = self.run_scope(platform, [changed("README.md")], jobs=jobs)
            self.assertEqual(actual, "tier=full")


class ScopeStructure(unittest.TestCase):
    def test_event_filters_cannot_hide_old_rename_names(self):
        for platform in PLATFORMS:
            text = (REPO / f".github/workflows/cmake-{platform}.yml").read_text()
            trigger = text.split("concurrency:", 1)[0]
            self.assertNotIn("paths-ignore:", trigger)
            self.assertNotIn("paths:", trigger)
            self.assertIn("workflow_dispatch:", trigger)
            self.assertIn("docs/RELEASE_NOTES.md", scope_script(platform))

    def test_same_release_allowlist_and_comparison_checks_on_both_platforms(self):
        scripts = [scope_script(platform) for platform in PLATFORMS]
        lists = [re.search(r"(?m)^release_only='([^']+)'$", script)[1] for script in scripts]
        self.assertEqual(lists[0], lists[1])
        for name in RELEASE_FILES:
            self.assertIsNotNone(re.fullmatch(lists[0], name))
        for platform, script in zip(PLATFORMS, scripts):
            self.assertIn('ignored="$ignored|$release_only"', script)
            self.assertIn('grep -qvE "$release_only"', script)
            self.assertIn('comparison=$(gh api', script)
            self.assertNotIn('docs/release-stats/**', (REPO / f".github/workflows/cmake-{platform}.yml").read_text())

    def test_lightweight_workflow_covers_scope_and_release_tests(self):
        text = (REPO / ".github/workflows/release-infrastructure-tests.yml").read_text()
        for name in (RELEASE_TEST, "test/release/test_ci_scope.py", RELEASE_WORKFLOW,
                     ".github/workflows/cmake-windows.yml", ".github/workflows/cmake-linux.yml",
                     ".github/workflows/release-infrastructure-tests.yml", "scripts/release/verification.py",
                     "test/release/test_verification_contract.py", "test/release/test_release_v6.py", "test/release/fixtures/original_verification.py", "test/release/fixtures/native_v4_manifest.json",
                     "scripts/release/native_macos_release.py", "test/release/test_native_macos_release.py", "test/release/test_native_release_delivery.py", "scripts/release/NATIVE_MACOS.md", "docs/RELEASING.md"):
            self.assertEqual(text.count("- '" + name + "'"), 2)
        self.assertIn("contents: read", text)
        self.assertIn("persist-credentials: false", text)
        self.assertNotIn("pull_request_target", text)
        self.assertIn("workflow_dispatch:", text)

    @unittest.skipUnless(shutil.which("bash"), "bash is required for shell syntax inspection")
    def test_scope_shell_syntax(self):
        for platform in PLATFORMS:
            subprocess.run(["bash", "-n"], input=scope_script(platform), text=True, check=True)


if __name__ == "__main__":
    unittest.main()
