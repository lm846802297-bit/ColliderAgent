"""Verify record selection and invocation without treating fixtures as results."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "validate_tracked_rcrps.py"
SPEC = importlib.util.spec_from_file_location("validate_tracked_rcrps", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
FIXTURES = Path(__file__).resolve().parents[2] / "docs" / "schemas" / "tests" / "rcrps_v1_0_1_fixtures.py"
FIXTURE_SPEC = importlib.util.spec_from_file_location("rcrps_fixtures", FIXTURES)
FIXTURE_MODULE = importlib.util.module_from_spec(FIXTURE_SPEC)
FIXTURE_SPEC.loader.exec_module(FIXTURE_MODULE)


class TrackedResultTests(unittest.TestCase):
    def test_selects_only_canonical_result_records(self):
        paths = [
            "results/run-1/run_manifest.json",
            "paper-reproduction/123/results/run-2/result_summary.json",
            "research/a/results/run-3/validation_report.json",
            "docs/schemas/tests/fixtures/results/invalid/run_manifest.json",
            "research/unrelated/run_manifest.json",
            "results/run-1/other.json",
        ]
        self.assertEqual(MODULE.select_records(paths), sorted(paths[:3]))

    def test_empty_inventory_is_reported_without_invoking_validator(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(subprocess, "check_output", return_value=b""), patch.object(subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()) as output:
            MODULE.validate(Path(directory))
        run.assert_not_called()
        self.assertIn("No tracked RCRPS result records", output.getvalue())

    def test_tracked_records_are_passed_to_validator(self):
        tracked = b"results/run-1/run_manifest.json\0results/run-1/result_summary.json\0"
        with tempfile.TemporaryDirectory() as directory, patch.object(subprocess, "check_output", return_value=tracked), patch.object(subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()):
            MODULE.validate(Path(directory))
        command = run.call_args.args[0]
        self.assertIn("--repo-root", command)
        self.assertIn("results/run-1/run_manifest.json", command)
        self.assertIn("results/run-1/result_summary.json", command)
        self.assertTrue(run.call_args.kwargs["check"])

    def test_real_validator_accepts_fixture_and_rejects_invalid_record(self):
        project = Path(__file__).resolve().parents[2]
        tracked = b"results/run-1/result_summary.json\0"
        real_run = subprocess.run

        def quiet_run(*args, **kwargs):
            return real_run(*args, capture_output=True, text=True, **kwargs)

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            schemas = root / "docs" / "schemas"
            schemas.mkdir(parents=True)
            for name in ("validate_result_records.py", "research-result-record-v1.0.1.schema.json"):
                shutil.copyfile(project / "docs" / "schemas" / name, schemas / name)
            record = root / "results" / "run-1" / "result_summary.json"
            record.parent.mkdir(parents=True)
            record.write_text(json.dumps(FIXTURE_MODULE.minimal_result_summary("1.0.1")), encoding="utf-8")
            with patch.object(subprocess, "check_output", return_value=tracked), patch.object(subprocess, "run", side_effect=quiet_run), contextlib.redirect_stdout(io.StringIO()):
                MODULE.validate(root)
                record.write_text("{invalid json", encoding="utf-8")
                with self.assertRaises(subprocess.CalledProcessError):
                    MODULE.validate(root)


if __name__ == "__main__":
    unittest.main()
