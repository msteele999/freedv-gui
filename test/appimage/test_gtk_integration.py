#!/usr/bin/env python3
"""AppImage helpers only: fake launchers and a standalone native GTK probe.
No GUI, AppImage build, network, audio device or installed GTK is required.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


class LauncherTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="freedv-gtk-launcher-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.app = self.root / "App With Spaces"
        self.env = dict(os.environ, APPDIR=str(self.app))
        self.env.pop("LD_PRELOAD", None)
        executable(self.app / "usr/bin/host-gtk-check",
                   '#!/bin/bash\nprintf "%s" "${LD_LIBRARY_PATH-unset}" > "$APPDIR/probe-env"\n'
                   'echo compatible\nexit "${PROBE_RESULT:-0}"\n')
        executable(self.app / "usr/bin/freedv",
                   '#!/bin/bash\nprintf "%s\\n" "$LD_LIBRARY_PATH" "${GTK_TEST_HOOK-unset}" "$@" > "$APPDIR/launched"\n')
        executable(self.app / "usr/share/freedv-appimage/gtk-hook.sh", 'export GTK_TEST_HOOK=loaded\n')

    def launch(self, choice="auto", probe=0):
        env = dict(self.env, FREEDV_APPIMAGE_GTK=choice, PROBE_RESULT=str(probe),
                   LD_LIBRARY_PATH=str(self.root / "foreign/fallback"))
        return subprocess.run(["bash", "-e", str(ROOT / "appimage/AppRun.sh"), "argument with spaces"],
                              env=env, text=True, capture_output=True, timeout=10)

    def test_system_isolated_from_inherited_library_paths(self):
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Using the system's GTK", result.stdout)
        self.assertEqual((self.app / "probe-env").read_text(), "unset")
        self.assertEqual((self.app / "launched").read_text().splitlines(),
                         [str(self.app / "usr/lib"), "unset", "argument with spaces"])

    def test_auto_fallback_loads_only_selected_stack_and_hook(self):
        result = self.launch(probe=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Using the bundled GTK", result.stdout)
        self.assertEqual((self.app / "launched").read_text().splitlines(),
                         [str(self.app / "usr/lib/fallback") + ":" + str(self.app / "usr/lib"),
                          "loaded", "argument with spaces"])

    def test_forced_system_and_bundled_bypass_probe(self):
        for choice, hook in (("system", "unset"), ("bundled", "loaded")):
            with self.subTest(choice=choice):
                result = self.launch(choice, probe=1)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse((self.app / "probe-env").exists())
                self.assertEqual((self.app / "launched").read_text().splitlines()[1], hook)

    def test_invalid_override_never_launches(self):
        result = self.launch("invalid")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.app / "launched").exists())


class ProbeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="freedv-gtk-probe-")
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.probe = cls.root / "probe"
        source = cls.root / "gtk-stub.c"
        source.write_text("unsigned gtk_get_major_version(void) { return 3; }\n"
                          "unsigned gtk_get_minor_version(void) { return 24; }\n"
                          "unsigned gtk_get_micro_version(void) { return 99; }\n"
                          "const unsigned glib_major_version=2, glib_minor_version=80, glib_micro_version=0;\n")
        cls.library = cls.root / "libgtk-stub.so"
        subprocess.run(["cc", "-shared", "-fPIC", str(source), "-o", str(cls.library)], check=True,
                       capture_output=True, timeout=30)
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        str(ROOT / "appimage/host-gtk-check.c"), "-ldl", "-o", str(cls.probe)],
                       check=True, capture_output=True, timeout=30)

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="freedv-gtk-manifests-")
        self.addCleanup(temp.cleanup)
        self.manifests = Path(temp.name)
        (self.manifests / "host-libs.txt").write_text(str(self.library) + "\n")
        (self.manifests / "host-symbols.txt").write_text("gtk_get_major_version\n")
        (self.manifests / "min-versions.txt").write_text("gtk 3.24.0\nglib 2.76.0\n")

    def probe_result(self):
        return subprocess.run([str(self.probe), str(self.manifests)], capture_output=True,
                              text=True, timeout=10)

    def test_complete_compatible_manifests(self):
        result = self.probe_result()
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_incomplete_or_malformed_versions_fail_closed(self):
        for text in ("", "gtk 3.24.0\n", "glib 2.76.0\n",
                     "gtk 3.24.0\ngtk 3.24.0\nglib 2.76.0\n",
                     "gtk 3.24.0junk\nglib 2.76.0\n", "gtk invalid\nglib 2.76.0\n"):
            with self.subTest(text=text):
                (self.manifests / "min-versions.txt").write_text(text)
                self.assertNotEqual(self.probe_result().returncode, 0)

    def test_newer_required_versions_fail(self):
        for text in ("gtk 4.0.0\nglib 2.76.0\n", "gtk 3.25.0\nglib 2.76.0\n",
                     "gtk 3.24.0\nglib 2.81.0\n"):
            with self.subTest(text=text):
                (self.manifests / "min-versions.txt").write_text(text)
                self.assertNotEqual(self.probe_result().returncode, 0)

    def test_missing_library_symbol_or_manifest_fails(self):
        for name, bad in (("host-libs.txt", str(self.root / "absent.so") + "\n"),
                          ("host-symbols.txt", "not_a_real_required_symbol\n"),
                          ("host-symbols.txt", ""), ("host-libs.txt", "")):
            with self.subTest(name=name, bad=bad):
                path = self.manifests / name
                original = path.read_text()
                path.write_text(bad)
                self.assertNotEqual(self.probe_result().returncode, 0)
                path.write_text(original)
        (self.manifests / "min-versions.txt").unlink()
        self.assertNotEqual(self.probe_result().returncode, 0)


class SplitFailureTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="freedv-gtk-split-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = self.root / "AppDir"
        self.lib = self.app / "usr/lib"
        self.lib.mkdir(parents=True)
        (self.lib / "libgtk-3.so.0").write_text("fixture")
        (self.lib / "libglib-2.0.so.0").write_text("fixture")
        executable(self.app / "AppRun", "#!/bin/bash\n# linuxdeploy-plugin-gtk.sh\n")
        executable(self.app / "apprun-hooks/linuxdeploy-plugin-gtk.sh", "#!/bin/bash\n")
        self.bin = self.root / "bin"
        executable(self.bin / "readelf", '#!/bin/bash\n'
                   '[ "${FAIL_TOOL:-}" != readelf ] || exit 22\n'
                   'echo "(NEEDED) Shared library: [libgtk-3.so.0]"\n'
                   'echo "(NEEDED) Shared library: [libglib-2.0.so.0]"\n')
        executable(self.bin / "nm", '#!/bin/bash\n'
                   '[ "${FAIL_TOOL:-}" != nm ] || exit 23\n'
                   'if [ "$2" = --undefined-only ]; then echo " U gtk_symbol"; else echo "0 T gtk_symbol"; fi\n')
        executable(self.bin / "pkg-config", '#!/bin/bash\nexit 24\n')
        executable(self.bin / "cc", '#!/bin/bash\ntouch "$CC_REACHED"\nexit 25\n')

    def split(self, **env):
        return subprocess.run(["bash", "-e", str(ROOT / "appimage/split-gtk.sh"), str(self.app)],
                              env=dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
                                       CC_REACHED=str(self.root / "cc-reached"), **env),
                              capture_output=True, text=True, timeout=10)

    def test_pkg_config_failure_cannot_produce_valid_manifest(self):
        result = self.split()
        self.assertEqual(result.returncode, 24, result.stdout + result.stderr)
        self.assertFalse((self.root / "cc-reached").exists())

    def test_readelf_pipeline_failure_is_not_masked(self):
        result = self.split(FAIL_TOOL="readelf")
        self.assertEqual(result.returncode, 22, result.stdout + result.stderr)
        self.assertFalse((self.root / "cc-reached").exists())

    def test_nm_pipeline_failure_is_not_masked(self):
        result = self.split(FAIL_TOOL="nm")
        self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
        self.assertFalse((self.root / "cc-reached").exists())

    def test_external_symlink_rejected(self):
        target = self.root / "external-library"
        target.write_text("external")
        link = self.lib / "libexternal.so.0"
        link.symlink_to(target)
        result = self.split()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("external library symlink", result.stdout)

    def test_broken_symlink_rejected(self):
        (self.lib / "libbroken.so.0").symlink_to("absent.so")
        result = self.split()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("broken library symlink", result.stdout)


class SmokeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="freedv-gtk-smoke-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bin = self.root / "bin"
        self.work = self.root / "work"
        self.work.mkdir()
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
                        TMPDIR=str(self.work), TIMEOUT_ARGS=str(self.root / "timeout-args"))
        self.image = self.root / "fixture.AppImage"
        executable(self.image, '#!/bin/bash\n'
                   'if [ "${EXTRACT_FAIL:-0}" = 1 ]; then echo extraction-failed; exit 42; fi\n'
                   'mkdir -p squashfs-root\nprintf "#!/bin/bash\\nexit 0\\n" > squashfs-root/AppRun\n'
                   'chmod +x squashfs-root/AppRun\n')
        # These doubles exercise shell failure accounting, not a real display
        # server or GNU timeout timing. The live GTK CI jobs cover those.
        executable(self.bin / "timeout", '#!/bin/bash\nprintf "%s\\n" "$@" > "$TIMEOUT_ARGS"\n'
                   'if [ "$3" = 45s ] && [ "${TIMEOUT_RESULT:-0}" != 0 ]; then exit "$TIMEOUT_RESULT"; fi\n'
                   'shift 3\nexec "$@"\n')
        executable(self.bin / "xvfb-run", '#!/bin/bash\necho "Using the ${SMOKE_STACK:-system}\x27s GTK" > log\n'
                   'echo "${SMOKE_STATUS:-running}" > status\nexit "${DISPLAY_RESULT:-0}"\n')

    def run_smoke(self, **changes):
        env = dict(self.env, **changes)
        return subprocess.run(["bash", str(ROOT / "appimage/gtk-choice-test.sh"), str(self.image), "system"],
                              env=env, capture_output=True, text=True, timeout=10)

    def test_extraction_failure_does_not_start_display(self):
        result = self.run_smoke(EXTRACT_FAIL="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.returncode, 42)
        args = (self.root / "timeout-args").read_text().splitlines()
        self.assertEqual(args[2], "60s")  # the display command never ran
        self.assertTrue(list(self.work.glob("*/extract.log")))

    def test_timeout_and_display_failure_preserve_status_and_evidence(self):
        for changes, expected in (({"TIMEOUT_RESULT": "124"}, 124), ({"DISPLAY_RESULT": "23"}, 23)):
            with self.subTest(changes=changes):
                result = self.run_smoke(**changes)
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                self.assertNotIn("PASS:", result.stdout)
                self.assertTrue(list(self.work.iterdir()))

    def test_success_requires_selection_liveness_and_bounded_watchdog(self):
        for changes in ({"SMOKE_STACK": "wrong"}, {"SMOKE_STATUS": "stopped"}):
            with self.subTest(changes=changes):
                self.assertNotEqual(self.run_smoke(**changes).returncode, 0)
        result = self.run_smoke()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        args = (self.root / "timeout-args").read_text().splitlines()
        self.assertEqual(args[:3], ["--signal=TERM", "--kill-after=5s", "45s"])
        self.assertIn("PASS:", result.stdout)


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))
