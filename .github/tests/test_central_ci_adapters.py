"""Behavioral checks for the untrusted PR bridge and main-push dispatcher."""

import contextlib
import fnmatch
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
REPOSITORY = "lm846802297-bit/ColliderAgent"
SHA = "a" * 40


def workflow(filename):
    return yaml.load((WORKFLOWS / filename).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def script(filename):
    steps = workflow(filename)["jobs"]["dispatch"]["steps"]
    run = next(step["run"] for step in steps if "run" in step)
    lines = run.splitlines()
    assert lines[0] == "python - <<'PY'" and lines[-1] == "PY"
    return compile("\n".join(lines[1:-1]), filename, "exec")


class Response:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class AdapterTests(unittest.TestCase):
    def run_bridge(self, *, head_repo=REPOSITORY, sha=SHA, token="test-only", status=None):
        event = {"workflow_run": {
            "path": ".github/workflows/central-ci-pr-signal.yml",
            "event": "pull_request",
            "head_repository": {"full_name": head_repo},
            "head_sha": sha,
        }}
        calls = []

        def urlopen(request, timeout):
            calls.append(request)
            if status and len(calls) == 1:
                raise urllib.error.HTTPError(str(request), status, "test", {}, None)
            return Response()

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "event.json"
            path.write_text(json.dumps(event), encoding="utf-8")
            env = {"GITHUB_EVENT_PATH": str(path), "REPOSITORY": REPOSITORY, "TOKEN": token}
            with patch.object(os, "environ", {**os.environ, **env}), patch.object(urllib.request, "urlopen", urlopen), contextlib.redirect_stdout(io.StringIO()):
                try:
                    exec(script("central-ci-pr-dispatch.yml"), {})
                except SystemExit as exc:
                    return exc.code, calls
        return None, calls

    def run_push(self, *, event="push", manifest=False, token="test-only", sha=SHA):
        calls = []

        def urlopen(request, timeout):
            calls.append(request)
            return Response()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            if manifest:
                (root / ".central-ci.json").write_text("{}", encoding="utf-8")
            env = {"EVENT": event, "REPOSITORY": REPOSITORY, "SHA": sha, "TOKEN": token}
            with contextlib.chdir(root), patch.object(os, "environ", {**os.environ, **env}), patch.object(urllib.request, "urlopen", urlopen), contextlib.redirect_stdout(io.StringIO()):
                try:
                    exec(script("central-ci-dispatch.yml"), {})
                except SystemExit as exc:
                    return exc.code, calls
        return None, calls

    def test_existing_pr_and_main_path_coverage_is_preserved(self):
        signal = workflow("central-ci-pr-signal.yml")["on"]["pull_request"]
        push = workflow("central-ci-dispatch.yml")["on"]["push"]
        self.assertNotIn("branches", signal)
        self.assertEqual(push["branches"], ["main"])
        original_paths = (
            "docs/schemas/**",
            "docs/STRUCTURED_RESULT_DATA_STANDARD.md",
            "docs/STRUCTURED_RESULT_DATA_STANDARD_v1.0.1.md",
            "docs/STRUCTURED_RESULT_DATA_STANDARD_v1.0.1.zh-CN.md",
            ".github/workflows/collider-structured-result-validation.yml",
            "research/standards-lock.yaml",
            "research/standards-provenance/**",
            "research/**/task_briefs/**",
            "**/run_manifest.json",
            "**/result_summary.json",
            "**/validation_report.json",
            "results/**",
            "**/results/**",
            "AGENTS.md",
            ".github/workflows/standards-adoption-validation.yml",
        )
        for event, new in (("pull_request", signal), ("push", push)):
            for path in original_paths:
                with self.subTest(event=event, path=path):
                    self.assertTrue(any(fnmatch.fnmatchcase(path, pattern) for pattern in new["paths"]))

    def test_fork_is_skipped_before_network_access(self):
        result, calls = self.run_bridge(head_repo="other/ColliderAgent")
        self.assertEqual((result, calls), (0, []))

    def test_pre_manifest_pr_skips_without_token(self):
        result, calls = self.run_bridge(token="", status=404)
        self.assertEqual(result, 0)
        self.assertEqual(len(calls), 1)

    def test_non_404_manifest_error_fails(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.run_bridge(status=500)

    def test_pr_dispatches_exact_head_and_repository(self):
        result, calls = self.run_bridge()
        self.assertIsNone(result)
        self.assertEqual(calls[0], f"https://raw.githubusercontent.com/{REPOSITORY}/{SHA}/.central-ci.json")
        payload = json.loads(calls[1].data)["client_payload"]
        self.assertEqual((payload["repository"], payload["sha"]), (REPOSITORY, SHA))

    def test_manifest_pr_requires_token(self):
        result, calls = self.run_bridge(token="")
        self.assertEqual(result, "CENTRAL_CI_DISPATCH_TOKEN is missing")
        self.assertEqual(len(calls), 1)

    def test_pre_manifest_main_push_keeps_local_checks(self):
        self.assertEqual(self.run_push(token=""), (0, []))

    def test_manifest_main_push_dispatches_exact_sha(self):
        result, calls = self.run_push(manifest=True)
        self.assertIsNone(result)
        self.assertEqual(json.loads(calls[0].data)["client_payload"]["sha"], SHA)

    def test_manual_dispatch_does_not_silently_skip_missing_manifest(self):
        result, calls = self.run_push(event="workflow_dispatch")
        self.assertIsNone(result)
        self.assertEqual(len(calls), 1)

    def test_invalid_sha_is_rejected(self):
        result, calls = self.run_push(sha="not-a-sha")
        self.assertIsInstance(result, str)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
