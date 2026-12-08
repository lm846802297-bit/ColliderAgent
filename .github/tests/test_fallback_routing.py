"""Exercise local fallback routing with real Git tree identities."""

import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
REPOSITORY = "lm846802297-bit/ColliderAgent"
NAMES = ("collider-structured-result-validation.yml", "standards-adoption-validation.yml")


def workflow(name):
    return yaml.load((WORKFLOWS / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def route_script(name):
    steps = workflow(name)["jobs"]["route"]["steps"]
    run = next(step["run"] for step in steps if step.get("id") == "route")
    lines = run.splitlines()
    assert lines[0] == "python - <<'PY'" and lines[-1] == "PY"
    return compile("\n".join(lines[1:-1]), name, "exec")


class FallbackTests(unittest.TestCase):
    def route(self, name, event, *, head_repo=REPOSITORY, manifest=False, merge_diff=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "github_output"
            head_sha = ""
            merge_sha = ""
            if event == "pull_request" and head_repo == REPOSITORY:
                def git(*args):
                    return subprocess.check_output(
                        ["git", "-c", "user.name=CI Test", "-c", "user.email=ci@example.invalid",
                         "-c", "commit.gpgsign=false", *args],
                        cwd=root, text=True, stderr=subprocess.STDOUT,
                    ).strip()

                git("init", "-q")
                (root / "source.txt").write_text("head\n", encoding="utf-8")
                if manifest:
                    (root / ".central-ci.json").write_text("{}", encoding="utf-8")
                git("add", ".")
                git("commit", "-qm", "source head")
                head_sha = git("rev-parse", "HEAD")
                if not manifest:
                    (root / ".central-ci.json").write_text("{}", encoding="utf-8")
                elif merge_diff:
                    (root / "base-only.txt").write_text("merged base content\n", encoding="utf-8")
                git("add", ".")
                git("commit", "--allow-empty", "-qm", "simulated merge tree")
                merge_sha = git("rev-parse", "HEAD")
            env = {
                "GITHUB_EVENT_NAME": event,
                "GITHUB_REPOSITORY": REPOSITORY,
                "HEAD_REPOSITORY": head_repo,
                "HEAD_SHA": head_sha,
                "GITHUB_SHA": merge_sha,
                "GITHUB_OUTPUT": str(output),
            }
            with contextlib.chdir(root), patch.object(os, "environ", {**os.environ, **env}), contextlib.redirect_stdout(io.StringIO()):
                exec(route_script(name), {})
            return output.read_text(encoding="utf-8").strip()

    def test_routing_cases(self):
        cases = [
            ("pull_request", REPOSITORY, True, False, "required=false"),
            ("pull_request", REPOSITORY, True, True, "required=true"),
            ("pull_request", REPOSITORY, False, False, "required=true"),
            ("pull_request", "other/ColliderAgent", True, False, "required=true"),
            ("pull_request", "", False, False, "required=true"),
            ("workflow_dispatch", "", True, False, "required=true"),
        ]
        for name in NAMES:
            for event, head_repo, manifest, merge_diff, expected in cases:
                with self.subTest(workflow=name, event=event, head_repo=head_repo, manifest=manifest, merge_diff=merge_diff):
                    self.assertEqual(self.route(name, event, head_repo=head_repo, manifest=manifest, merge_diff=merge_diff), expected)

    def test_fallback_retains_original_pr_and_manual_entry_points(self):
        central_paths = set(workflow("central-ci-pr-signal.yml")["on"]["pull_request"]["paths"])
        for name in NAMES:
            data = workflow(name)
            self.assertIn("pull_request", data["on"])
            self.assertIn("workflow_dispatch", data["on"])
            self.assertNotIn("push", data["on"])
            self.assertEqual(set(data["on"]["pull_request"]["paths"]), central_paths)
            checkout = data["jobs"]["route"]["steps"][0]
            self.assertEqual(checkout["with"]["fetch-depth"], "2")
            self.assertNotIn("ref", checkout["with"])
            job = data["jobs"]["validate"]
            self.assertEqual(job["needs"], "route")
            self.assertIn("needs.route.outputs.required == 'true'", job["if"])
            self.assertTrue(job["steps"][0]["uses"].startswith("actions/checkout@"))
            self.assertNotIn("with", job["steps"][0])

    def test_structured_fallback_validates_records_and_adapter_tests(self):
        steps = workflow(NAMES[0])["jobs"]["validate"]["steps"]
        commands = "\n".join(step.get("run", "") for step in steps)
        self.assertIn("docs/schemas/tests", commands)
        self.assertIn(".github/tests", commands)
        self.assertIn(".github/scripts/validate_tracked_rcrps.py", commands)


if __name__ == "__main__":
    unittest.main()
