#!/usr/bin/env python3
"""Isolated release-notes scenarios; normal GUI automation remains suppressed."""
import os
import sys
import tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freedvtest
from test_main_window import check, check_equal, audio_devices, settings
from test_setup_wizard import finish_wizard

KEY = "/Application/LastAcknowledgedRelease"
OPT_IN = {"FREEDV_TEST_RELEASE_NOTES_STARTUP": "1"}


def release(app):
    value = app.get("releaseNotes.content")["value"]
    first = value.splitlines()[0]
    check(first.startswith("# What's New in FreeDV W2MWS."), "Embedded release title missing")
    check("FreeDV 3.0.0, with Both RADE Modes" in value and "Mark" in value, "Embedded notes incomplete")
    return int(first.rsplit(".", 1)[1])


def test_lifecycle():
    with tempfile.TemporaryDirectory() as folder:
        config = os.path.join(folder, "release.conf")
        with freedvtest.start(config=config, settings={"/FirstTimeUse": False}, env=OPT_IN) as app:
            app.wait_for_window("releaseNotes")
            current = release(app)
            app.close("releaseNotes")
            app.wait_for_window_closed("releaseNotes")
            check_equal(app.quit(), 0, "Exit after X")
        check_equal(int(freedvtest.read_config(config).get(KEY, 0)), 0, "X acknowledged release")
        with freedvtest.start(config=config, env=OPT_IN) as app:
            app.wait_for_window("releaseNotes")
            app.click("releaseNotes.ok")
            app.wait_for_window_closed("releaseNotes")
            # Read while the process still runs: acknowledgment must already be flushed.
            check_equal(int(freedvtest.read_config(config)[KEY]), current, "Immediate acknowledgment")
            check_equal(app.quit(), 0, "Exit after OK")
        with freedvtest.start(config=config, env=OPT_IN) as app:
            app.wait_for_window("main")
            app.command("ping")
            check(not app.window_exists("releaseNotes"), "Same release displayed again")
            app.menu("Help/Release Notes...")
            app.wait_for_window("releaseNotes")
            check_equal(release(app), current, "Manual embedded release")
            app.key("releaseNotes.content", "Escape")
            app.wait_for_window_closed("releaseNotes")
            check_equal(app.quit(), 0, "Exit after manual view")
        check_equal(int(freedvtest.read_config(config)[KEY]), current, "Manual view reset acknowledgment")


def test_suppression_and_themes():
    backgrounds = {}
    for mode in (0, 1, 2):
        with freedvtest.start(settings={"/FirstTimeUse": False, "/Appearance/Mode": mode}) as app:
            app.wait_for_window("main")
            app.command("ping")
            check(not app.window_exists("releaseNotes"), "Automatic notes blocked automation")
            app.menu("Help/Release Notes...")
            app.wait_for_window("releaseNotes")
            current = release(app)
            colors = app.get("releaseNotes.content")
            check(colors["background"] != colors["foreground"], "Notes have no readable contrast")
            backgrounds[mode] = colors["background"]
            app.click("releaseNotes.ok")
            app.wait_for_window_closed("releaseNotes")
            saved = freedvtest.read_config(app.config_path)
            check_equal(int(saved[KEY]), current, "Manual OK did not acknowledge")
            check_equal(int(saved["/Appearance/Mode"]), mode, "Appearance changed")
            check_equal(app.quit(), 0, "Exit after themed notes")

    check(backgrounds[1] != backgrounds[2], "Light and Dark notes use the same surface")


def test_wizard_sequence():
    # No automatic notes may cover the first-run wizard, even under test opt-in.
    with freedvtest.start(env=OPT_IN) as app:
        app.wait_for_window("wizard")
        check(not app.window_exists("releaseNotes"), "Notes covered the Setup Wizard")
        app.close("wizard")
        app.wait_for_window_closed("wizard")
        app.command("ping")
        check(not app.window_exists("releaseNotes"), "Cancelled wizard displayed automatic notes")
        app.menu("Help/Release Notes...")
        app.wait_for_window("releaseNotes")
        release(app)
        app.close("releaseNotes")
        app.wait_for_window_closed("releaseNotes")
        check_equal(app.quit(), 0, "Exit after cancelled wizard")
    with audio_devices():
        with freedvtest.start(settings=settings(FirstTimeUse=True), env=OPT_IN) as app:
            app.wait_for_window("wizard")
            check(not app.window_exists("releaseNotes"), "Notes covered configured wizard")
            finish_wizard(app)
            app.wait_for_window("releaseNotes")
            release(app)
            app.click("releaseNotes.ok")
            app.wait_for_window_closed("releaseNotes")
            check_equal(app.quit(), 0, "Exit after wizard and acknowledgment")


SCENARIOS = {"lifecycle": test_lifecycle, "suppression_and_themes": test_suppression_and_themes,
             "wizard_sequence": test_wizard_sequence}
if __name__ == "__main__":
    for name in sys.argv[1:] or SCENARIOS:
        SCENARIOS[name]()
        print("PASS", name)
