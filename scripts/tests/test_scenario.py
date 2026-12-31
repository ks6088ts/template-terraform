"""Mutate a copy of the repository and check that scenario.py reports each violation."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import scenario  # noqa: E402

SCENARIO = Path("infra/scenarios/azure_messaging")
MODULE = Path("infra/modules/azure/storage")


class ScenarioToolTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.repo = Path(directory.name)
        for path in scenario.repo_files():
            (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, self.repo / path)
        subprocess.run(["git", "init", "--quiet"], cwd=self.repo, check=True)

    def tool(self, *args):
        command = [sys.executable, "-B", "scripts/scenario.py", *args]
        return subprocess.run(command, cwd=self.repo, capture_output=True, text=True)

    def replace(self, path, old, new):
        text = (self.repo / path).read_text(encoding="utf-8")
        self.assertIn(old, text)
        (self.repo / path).write_text(text.replace(old, new, 1), encoding="utf-8")

    def append(self, path, text):
        with (self.repo / path).open("a", encoding="utf-8") as file:
            file.write(text)

    def assert_lint_reports(self, message):
        result = self.tool("lint")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(message, result.stderr)
        self.assertIn(", 1 convention errors", result.stdout, result.stderr)

    def test_repository_follows_conventions(self):
        result = self.tool("lint")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_scenario_version_must_be_pessimistic(self):
        text = (self.repo / SCENARIO / "versions.tf").read_text(encoding="utf-8")
        version = re.search(r'"~> (\d+\.\d+\.\d+)"', text)
        self.replace(SCENARIO / "versions.tf", version[0], f'"{version[1]}"')
        self.assert_lint_reports('must use "~> X.Y.Z"')

    def test_module_version_needs_the_next_major_as_upper_bound(self):
        text = (self.repo / MODULE / "versions.tf").read_text(encoding="utf-8")
        self.replace(MODULE / "versions.tf", re.search(r", < \d+\.0\.0", text)[0], "")
        self.assert_lint_reports("X+1.0.0")

    def test_module_must_not_configure_providers(self):
        self.append(MODULE / "main.tf", '\nprovider "azurerm" {\n  resource_provider_registrations = "none"\n}\n')
        self.assert_lint_reports("modules must not configure providers")

    def test_module_must_not_call_modules(self):
        self.append(MODULE / "main.tf", '\nmodule "nested" {\n  source = "../resource_group"\n}\n')
        self.assert_lint_reports("modules must not call other modules")

    def test_tests_must_only_plan(self):
        self.replace(SCENARIO / "azure_messaging.tftest.hcl", "command = plan", "command = apply")
        self.assert_lint_reports("must set command = plan")

    def test_scenario_needs_a_test(self):
        (self.repo / SCENARIO / "azure_messaging.tftest.hcl").unlink()
        self.assert_lint_reports("add azure_messaging.tftest.hcl")

    def test_azurerm_must_not_register_providers_implicitly(self):
        self.replace(SCENARIO / "providers.tf", '  resource_provider_registrations = "none"\n', "")
        self.assert_lint_reports('resource_provider_registrations = "none"')

    def test_scripts_must_be_executable(self):
        (self.repo / "infra/scenarios/azure_container_apps/scripts/verify_deployment.sh").chmod(0o644)
        self.assert_lint_reports("run chmod +x")

    def test_catalog_must_list_every_scenario(self):
        self.replace("README.ja.md", f"(./{SCENARIO}/README.ja.md)", "(./)")
        self.assert_lint_reports("README.ja.md: add azure_messaging")

    def test_every_scenario_declares_live_coverage(self):
        path = self.repo / "infra/scenarios/ci.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        del config["azure_messaging"]
        path.write_text(json.dumps(config), encoding="utf-8")
        self.assert_lint_reports("declare azure_messaging")

    def test_skipping_live_coverage_needs_a_reason(self):
        path = self.repo / "infra/scenarios/ci.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        config["azure_messaging"] = {"live": False}
        path.write_text(json.dumps(config), encoding="utf-8")
        self.assert_lint_reports("needs a reason")

    def test_new_scenario_fails_lint_until_its_todos_are_resolved(self):
        for name in ("azure_example", "aws_example", "google_example", "github_example",
                     "databricks_example", "cloudflare_example", "example_scenario"):
            with self.subTest(name):
                result = self.tool("new", name)
                self.assertEqual(result.returncode, 0, result.stderr)
                result = self.tool("lint")
                self.assertEqual(result.returncode, 1)
                reported = {line.split(": resolve ")[0] for line in result.stderr.splitlines()}
                self.assertIn(f"infra/scenarios/{name}/README.md", reported)
                self.assertTrue(all(": resolve " in line for line in result.stderr.splitlines()), result.stderr)
                for path in reported:
                    file = self.repo / path
                    file.write_text(file.read_text(encoding="utf-8").replace(scenario.TODO, "Done"), encoding="utf-8")
                result = self.tool("lint")
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_new_scenario_never_overwrites(self):
        before = (self.repo / SCENARIO / "main.tf").read_bytes()
        result = self.tool("new", "azure_messaging")
        self.assertEqual(result.returncode, 1)
        self.assertIn("already exists", result.stderr)
        self.assertEqual((self.repo / SCENARIO / "main.tf").read_bytes(), before)

    def test_matrix_includes_new_scenarios_without_workflow_changes(self):
        self.tool("new", "azure_example")
        path = self.repo / "infra/scenarios/ci.json"
        config = json.loads(path.read_text(encoding="utf-8"))
        config["azure_example"] = {"live": True}
        path.write_text(json.dumps(config), encoding="utf-8")
        outputs = dict(line.split("=", 1) for line in self.tool("matrix").stdout.splitlines())
        self.assertIn("azure", json.loads(outputs["offline"]))
        self.assertIn("azure_example", json.loads(outputs["live"])["azure"])


if __name__ == "__main__":
    unittest.main()
