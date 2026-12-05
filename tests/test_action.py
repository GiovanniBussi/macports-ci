"""Exercise the action boundary without installing software or using sudo."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ActionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.workspace = Path(self.temp.name)
        self.action = self.workspace / "action directory"
        self.action.mkdir()
        (self.action / "macports-ci").write_text(
            'python3 -c \'import json, sys; print(json.dumps(sys.argv[1:]))\' "$@"\n'
            'if [[ "$1" == install ]]; then export ACTION_INSTALLED=yes; fi\n'
            'if [[ "$1" == localports && "${EXPECT_INSTALL:-}" == yes ]]; then\n'
            '  test "${ACTION_INSTALLED:-}" = yes || return 99\n'
            'fi\n'
            'return "${MOCK_STATUS:-0}"\n'
        )
        self.env = dict(
            os.environ,
            RUNNER_OS="macOS",
            GITHUB_WORKSPACE=str(self.workspace),
            MACPORTS_CI_ACTION_PATH=str(self.action),
            MACPORTS_CI_COMMAND="install",
            MACPORTS_CI_VERSION="",
            MACPORTS_CI_PREFIX="/opt/local",
            MACPORTS_CI_SOURCE="false",
            MACPORTS_CI_SYNC="rsync",
            MACPORTS_CI_REMOVE_BREW="false",
            MACPORTS_CI_LOCAL_PORTS="",
            MACPORTS_CI_CCACHE_SAVE="false",
        )

    def run_action(self, **inputs):
        env = dict(self.env)
        env.update(inputs)
        return subprocess.run(
            ["bash", str(ROOT / ".github/run-action.sh")],
            env=env, cwd="/", text=True, capture_output=True,
        )

    def calls(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_default_install(self):
        self.assertEqual(self.calls(self.run_action()), [
            ["install", "--prefix=/opt/local", "--sync=rsync"],
        ])

    def test_configured_install_then_localports(self):
        # Shell metacharacters and spaces must remain literal input data.
        ports = "ports $(touch injected)"
        (self.workspace / ports).mkdir()
        result = self.run_action(
            MACPORTS_CI_PREFIX="/opt/custom prefix",
            MACPORTS_CI_VERSION="2.12.1",
            MACPORTS_CI_SYNC="tarball",
            MACPORTS_CI_SOURCE="true",
            MACPORTS_CI_REMOVE_BREW="true",
            MACPORTS_CI_LOCAL_PORTS=ports,
            EXPECT_INSTALL="yes",
        )
        self.assertEqual(self.calls(result), [
            ["install", "--prefix=/opt/custom prefix", "--sync=tarball",
             "--version=2.12.1", "--source", "--remove-brew"],
            ["localports", ports],
        ])
        self.assertFalse((self.workspace / "injected").exists())

    def test_localports_only(self):
        (self.workspace / "ports").mkdir()
        self.assertEqual(self.calls(self.run_action(
            MACPORTS_CI_COMMAND="localports", MACPORTS_CI_LOCAL_PORTS="ports",
        )), [["localports", "ports"]])

    def test_ccache_restore_and_save(self):
        for save, expected in [("false", ["ccache"]), ("true", ["ccache", "--save"])]:
            with self.subTest(save=save):
                self.assertEqual(self.calls(self.run_action(
                    MACPORTS_CI_COMMAND="ccache", MACPORTS_CI_CCACHE_SAVE=save,
                )), [expected])

    def test_invalid_inputs_fail_before_invoking_helper(self):
        invalid = [
            {"RUNNER_OS": "Linux"},
            {"MACPORTS_CI_COMMAND": "unknown"},
            {"MACPORTS_CI_SOURCE": "yes"},
            {"MACPORTS_CI_REMOVE_BREW": "yes"},
            {"MACPORTS_CI_CCACHE_SAVE": "yes"},
            {"MACPORTS_CI_SYNC": "unknown"},
            {"MACPORTS_CI_VERSION": "invalid"},
            {"MACPORTS_CI_PREFIX": "relative"},
            {"MACPORTS_CI_PREFIX": "/opt/local\ninjected"},
            {"MACPORTS_CI_COMMAND": "localports"},
            {"MACPORTS_CI_LOCAL_PORTS": "missing"},
        ]
        for inputs in invalid:
            with self.subTest(inputs=inputs):
                result = self.run_action(**inputs)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("macports-ci action:", result.stderr)

    def test_helper_failure_stops_before_registering_ports(self):
        (self.workspace / "ports").mkdir()
        result = self.run_action(MOCK_STATUS="23", MACPORTS_CI_LOCAL_PORTS="ports")
        self.assertEqual(result.returncode, 23)
        self.assertEqual(len(result.stdout.splitlines()), 1)

    def test_standalone_and_sourced_helper_preserve_failure(self):
        helper = str(ROOT / "macports-ci")
        commands = [
            [helper, "unknown"],
            ["bash", "-c", 'source "$1" unknown', "test", helper],
            ["bash", "-c", 'if source "$1" unknown; then exit 0; else exit "$?"; fi',
             "test", helper],
        ]
        for command in commands:
            with self.subTest(command=command):
                result = subprocess.run(command, text=True, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("unknown action", result.stderr)
