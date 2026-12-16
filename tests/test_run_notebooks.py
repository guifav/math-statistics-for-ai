"""Unit and integration tests for tools/run_notebooks.py."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
RUN_NOTEBOOKS_SCRIPT = TOOLS_DIR / "run_notebooks.py"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import run_notebooks as rn  # noqa: E402

HAS_NBCLIENT = (
    importlib.util.find_spec("nbformat") is not None
    and importlib.util.find_spec("nbclient") is not None
)


def _minimal_nb(cells: list[dict]) -> dict:
    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
        },
        "cells": cells,
    }


def _md(source: str, cell_id: str) -> dict:
    return {"cell_type": "markdown", "id": cell_id, "metadata": {}, "source": source}


def _code(source: str, cell_id: str, tags: list[str] | None = None) -> dict:
    return {
        "cell_type": "code",
        "id": cell_id,
        "metadata": {"tags": tags} if tags is not None else {},
        "execution_count": None,
        "outputs": [],
        "source": source,
    }


def _run_cli_subprocess(*args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(RUN_NOTEBOOKS_SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        timeout=timeout,
    )


class RunNotebooksCLITestCase(unittest.TestCase):
    """Tests for CLI parsing, discovery, helpers, and report-collision safety.

    These tests run even in pure-stdlib Python environments without nbclient.
    """

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self._tmpdir.name)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _run_cli(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
        return _run_cli_subprocess(*args, timeout=timeout)

    def _write_nb(self, name: str, cells: list[dict] | None = None) -> Path:
        path = self.tmpdir / name
        payload = _minimal_nb(cells if cells is not None else [_md("# Test", "m1"), _code("x = 1", "c1")])
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path

    def test_mutually_exclusive_target_flags_exit_2(self) -> None:
        nb = self._write_nb("a.ipynb")
        combos = [
            ("--single", str(nb), "--module", "00-matematica"),
            ("--single", str(nb), "--files", str(nb)),
            ("--module", "00-matematica", "--files", str(nb)),
        ]
        for args in combos:
            with self.subTest(args=args):
                proc = self._run_cli(*args)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("not allowed with argument", proc.stderr)

    def test_missing_file_and_missing_module_exit_2(self) -> None:
        missing = str(self.tmpdir / "does_not_exist.ipynb")

        proc_single = self._run_cli("--single", missing)
        self.assertEqual(proc_single.returncode, 2)
        self.assertIn("path not found", proc_single.stderr)

        proc_files = self._run_cli("--files", missing)
        self.assertEqual(proc_files.returncode, 2)
        self.assertIn("path not found", proc_files.stderr)

        proc_mod = self._run_cli("--module", "99-modulo-inexistente")
        self.assertEqual(proc_mod.returncode, 2)
        self.assertIn("path not found", proc_mod.stderr)

    def test_report_collision_direct_path_exit_2_without_truncating(self) -> None:
        nb = self._write_nb("target.ipynb")
        original = nb.read_bytes()

        proc = self._run_cli("--single", str(nb), "--report", str(nb))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("collides", proc.stderr)
        self.assertEqual(nb.read_bytes(), original)

    def test_report_collision_symlink_exit_2_without_truncating(self) -> None:
        nb = self._write_nb("target.ipynb")
        original = nb.read_bytes()
        link = self.tmpdir / "link_to_target.jsonl"
        os.symlink(nb, link)

        proc = self._run_cli("--single", str(nb), "--report", str(link))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("collides", proc.stderr)
        self.assertEqual(nb.read_bytes(), original)

    def test_report_collision_hardlink_exit_2_without_truncating(self) -> None:
        nb = self._write_nb("target.ipynb")
        original = nb.read_bytes()
        hardlink = self.tmpdir / "hardlink_to_target.jsonl"
        os.link(nb, hardlink)

        proc = self._run_cli("--single", str(nb), "--report", str(hardlink))
        self.assertEqual(proc.returncode, 2)
        self.assertIn("collides", proc.stderr)
        self.assertEqual(nb.read_bytes(), original)

    def test_discover_deduplicates_files_and_resolves_single(self) -> None:
        nb1 = self._write_nb("one.ipynb")
        nb2 = self._write_nb("two.ipynb")

        self.assertEqual(rn.discover(single=str(nb1)), [nb1.resolve()])
        self.assertEqual(
            rn.discover(files=[str(nb1), str(nb2), str(nb1)]),
            [nb1.resolve(), nb2.resolve()],
        )
        self.assertEqual(rn.discover(files=[str(nb1), str(self.tmpdir / "nope.ipynb")]), [])

    def test_paths_collide_helper(self) -> None:
        nb = self._write_nb("same.ipynb")
        other = self._write_nb("other.ipynb")
        sym = self.tmpdir / "sym.ipynb"
        hard = self.tmpdir / "hard.ipynb"
        os.symlink(nb, sym)
        os.link(nb, hard)

        self.assertTrue(rn._paths_collide(nb, nb))
        self.assertTrue(rn._paths_collide(nb, sym))
        self.assertTrue(rn._paths_collide(nb, hard))
        self.assertFalse(rn._paths_collide(nb, other))
        self.assertFalse(rn._paths_collide(nb, self.tmpdir / "future_report.jsonl"))

    def test_report_collision_against_non_selected_repo_notebook_with_no_write(self) -> None:
        fake_nb_root = self.tmpdir / "notebooks" / "00-matematica"
        fake_nb_root.mkdir(parents=True)
        selected = fake_nb_root / "0_1_sel.ipynb"
        other_repo_nb = fake_nb_root / "0_2_other.ipynb"
        selected.write_text(json.dumps(_minimal_nb([_md("# S", "m1"), _code("x = 1", "c1")])), encoding="utf-8")
        other_content = json.dumps(_minimal_nb([_md("# Other", "m1"), _code("y = 2", "c1")]))
        other_repo_nb.write_text(other_content, encoding="utf-8")

        stderr_buf = io.StringIO()
        argv = [
            str(RUN_NOTEBOOKS_SCRIPT),
            "--files",
            str(selected),
            "--no-write",
            "--report",
            str(other_repo_nb),
        ]
        with mock.patch.object(rn, "NB_ROOT", self.tmpdir / "notebooks"), mock.patch.object(
            sys, "argv", argv
        ), contextlib.redirect_stderr(stderr_buf):
            rc = rn.main()

        self.assertEqual(rc, 2)
        self.assertIn("collides", stderr_buf.getvalue())
        self.assertEqual(other_repo_nb.read_text(encoding="utf-8"), other_content)

    def test_report_collision_against_notebook_outside_notebooks_dir(self) -> None:
        fake_root = self.tmpdir / "repo"
        nb_dir = fake_root / "notebooks" / "00-matematica"
        fixture_dir = fake_root / "tests" / "fixtures"
        nb_dir.mkdir(parents=True)
        fixture_dir.mkdir(parents=True)
        selected = nb_dir / "0_1_sel.ipynb"
        outside_nb = fixture_dir / "other.ipynb"
        selected.write_text(json.dumps(_minimal_nb([_md("# S", "m1"), _code("x = 1", "c1")])), encoding="utf-8")
        outside_content = json.dumps(_minimal_nb([_md("# Fixture", "m1"), _code("z = 3", "c1")]))
        outside_nb.write_text(outside_content, encoding="utf-8")

        stderr_buf = io.StringIO()
        argv = [
            str(RUN_NOTEBOOKS_SCRIPT),
            "--single",
            str(selected),
            "--no-write",
            "--report",
            str(outside_nb),
        ]
        with mock.patch.object(rn, "ROOT", fake_root), mock.patch.object(
            rn, "NB_ROOT", fake_root / "notebooks"
        ), mock.patch.object(sys, "argv", argv), contextlib.redirect_stderr(stderr_buf):
            rc = rn.main()

        self.assertEqual(rc, 2)
        self.assertIn("collides", stderr_buf.getvalue())
        self.assertEqual(outside_nb.read_text(encoding="utf-8"), outside_content)

    def test_report_collision_against_checkpoint_notebook_discovered_by_repo_scan(self) -> None:
        fake_root = self.tmpdir / "repo_ckpt"
        nb_dir = fake_root / "notebooks" / "00-matematica"
        ckpt_dir = nb_dir / ".ipynb_checkpoints"
        ckpt_dir.mkdir(parents=True)
        selected = nb_dir / "0_1_sel.ipynb"
        ckpt_nb = ckpt_dir / "0_1_sel-checkpoint.ipynb"
        selected.write_text(json.dumps(_minimal_nb([_md("# S", "m1"), _code("x = 1", "c1")])), encoding="utf-8")
        ckpt_content = json.dumps(_minimal_nb([_md("# Ckpt", "m1"), _code("w = 9", "c1")]))
        ckpt_nb.write_text(ckpt_content, encoding="utf-8")

        stderr_buf = io.StringIO()
        argv = [
            str(RUN_NOTEBOOKS_SCRIPT),
            "--single",
            str(selected),
            "--no-write",
            "--report",
            str(ckpt_nb),
        ]
        with mock.patch.object(rn, "ROOT", fake_root), mock.patch.object(
            rn, "NB_ROOT", fake_root / "notebooks"
        ), mock.patch.object(sys, "argv", argv), contextlib.redirect_stderr(stderr_buf):
            rc = rn.main()

        self.assertEqual(rc, 2)
        self.assertIn("collides", stderr_buf.getvalue())
        self.assertEqual(ckpt_nb.read_text(encoding="utf-8"), ckpt_content)

    def test_run_cli_passes_default_and_custom_timeout_to_subprocess(self) -> None:
        exec_case = RunNotebooksExecutionTestCase("test_valid_notebook_no_write_strict_exit_0_and_intact")
        with mock.patch("subprocess.run") as mock_run:
            self._run_cli("--help")
            self.assertEqual(mock_run.call_args.kwargs["timeout"], 120)
            self._run_cli("--help", timeout=45)
            self.assertEqual(mock_run.call_args.kwargs["timeout"], 45)
            exec_case._run_cli("--help")
            self.assertEqual(mock_run.call_args.kwargs["timeout"], 120)
            exec_case._run_cli("--help", timeout=33)
            self.assertEqual(mock_run.call_args.kwargs["timeout"], 33)

    def test_execution_test_case_fails_hard_when_nbclient_missing(self) -> None:
        # Astra A50: RunNotebooksExecutionTestCase must not be decorated with skipUnless
        self.assertFalse(getattr(RunNotebooksExecutionTestCase, "__unittest_skip__", False))
        with mock.patch(f"{__name__}.HAS_NBCLIENT", False):
            with self.assertRaises(AssertionError):
                RunNotebooksExecutionTestCase.setUpClass()

    def test_exercise_only_and_collect_cell_errors_helpers(self) -> None:
        scaffold_cell = SimpleNamespace(
            cell_type="code",
            metadata={"tags": ["exercise"]},
            outputs=[{"output_type": "error", "ename": "NotImplementedError", "evalue": "fill"}],
            get=lambda k, d=None: {"metadata": {"tags": ["exercise"]}, "outputs": [{"output_type": "error", "ename": "NotImplementedError", "evalue": "fill"}]}.get(k, d),
        )
        normal_err_cell = SimpleNamespace(
            cell_type="code",
            metadata={"tags": []},
            outputs=[{"output_type": "error", "ename": "ValueError", "evalue": "bad value"}],
            get=lambda k, d=None: {"metadata": {"tags": []}, "outputs": [{"output_type": "error", "ename": "ValueError", "evalue": "bad value"}]}.get(k, d),
        )
        md_cell = SimpleNamespace(
            cell_type="markdown",
            metadata={},
            get=lambda k, d=None: {}.get(k, d),
        )

        self.assertTrue(rn._is_exercise_only({"metadata": {"tags": ["exercise"]}}))
        self.assertFalse(rn._is_exercise_only({"metadata": {"tags": ["exercise", "solution"]}}))
        self.assertFalse(rn._is_exercise_only({"metadata": {"tags": ["solution"]}}))

        fake_nb = SimpleNamespace(cells=[md_cell, scaffold_cell, normal_err_cell])
        n_cells, n_errors, scaffold_errors, first_error, first_error_cell = rn._collect_cell_errors(fake_nb)
        self.assertEqual(n_cells, 2)
        self.assertEqual(n_errors, 2)
        self.assertEqual(scaffold_errors, 1)
        self.assertEqual(first_error, "NotImplementedError: fill")
        self.assertEqual(first_error_cell, 2)

        self.assertFalse(rn._record_is_failure({"status": "ok", "n_errors": 0, "scaffold_errors": 0}))
        self.assertTrue(rn._record_is_failure({"status": "ok", "n_errors": 1}))
        self.assertTrue(rn._record_is_failure({"status": "ok", "n_errors": 0, "scaffold_errors": 1}))
        self.assertTrue(rn._record_is_failure({"status": "cell_error", "n_errors": 1}))

    def test_missing_execution_deps_preserves_report_and_returns_2(self) -> None:
        nb = self._write_nb("target.ipynb")
        existing_report = self.tmpdir / "existing_report.jsonl"
        sentinel = b'{"path": "prev.ipynb", "status": "ok"}\n'
        existing_report.write_bytes(sentinel)
        nonexistent_report = self.tmpdir / "new_dir" / "report.jsonl"

        for attr in ("nbformat", "_ScaffoldTolerantClient"):
            with self.subTest(missing=attr):
                with mock.patch.object(rn, attr, None):
                    # Existing report must not be truncated
                    stderr_buf = io.StringIO()
                    argv = [
                        str(RUN_NOTEBOOKS_SCRIPT),
                        "--single",
                        str(nb),
                        "--no-write",
                        "--report",
                        str(existing_report),
                    ]
                    with mock.patch.object(sys, "argv", argv), contextlib.redirect_stderr(stderr_buf):
                        rc = rn.main()
                    self.assertEqual(rc, 2)
                    self.assertIn("nbformat and nbclient are required", stderr_buf.getvalue())
                    self.assertEqual(existing_report.read_bytes(), sentinel)

                    # Non-existent report path and parent dir must not be created
                    stderr_buf2 = io.StringIO()
                    argv2 = [
                        str(RUN_NOTEBOOKS_SCRIPT),
                        "--single",
                        str(nb),
                        "--no-write",
                        "--report",
                        str(nonexistent_report),
                    ]
                    with mock.patch.object(sys, "argv", argv2), contextlib.redirect_stderr(stderr_buf2):
                        rc2 = rn.main()
                    self.assertEqual(rc2, 2)
                    self.assertFalse(nonexistent_report.exists())
                    self.assertFalse(nonexistent_report.parent.exists())

                    # Direct execute_one call still raises ModuleNotFoundError
                    with self.assertRaises(ModuleNotFoundError):
                        rn.execute_one(nb, timeout=30, allow_errors=False, write=False)


class RunNotebooksExecutionTestCase(unittest.TestCase):
    """Real nbclient execution tests (run in .venv and CI)."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        if not HAS_NBCLIENT:
            raise AssertionError(
                "nbformat and nbclient are required for execution tests (must not skip silently)"
            )

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self._tmpdir.name)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _run_cli(self, *args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
        return _run_cli_subprocess(*args, timeout=timeout)

    def _write_nb(self, name: str, cells: list[dict]) -> Path:
        path = self.tmpdir / name
        path.write_text(json.dumps(_minimal_nb(cells), indent=2), encoding="utf-8")
        return path

    def test_valid_notebook_no_write_strict_exit_0_and_intact(self) -> None:
        nb = self._write_nb(
            "valid.ipynb",
            [
                _md("# Notebook valido", "m1"),
                _code("x = 2 + 2\nprint(x)", "c1"),
            ],
        )
        original = nb.read_bytes()
        report = self.tmpdir / "report.jsonl"

        proc = self._run_cli(
            "--single",
            str(nb),
            "--no-write",
            "--strict",
            "--report",
            str(report),
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
        self.assertEqual(nb.read_bytes(), original)

        lines = [json.loads(line) for line in report.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 1)
        rec = lines[0]
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(rec["n_cells"], 1)
        self.assertEqual(rec["n_errors"], 0)
        self.assertIsNone(rec["first_error"])
        self.assertIsNone(rec["first_error_cell"])

    def test_failing_notebook_cell_3_no_write_strict_exit_1_and_intact(self) -> None:
        nb = self._write_nb(
            "broken.ipynb",
            [
                _md("# Notebook com erro na celula 3", "m1"),
                _code("a = 10", "c1"),
                _code("1 / 0", "c2"),
                _code("b = 20", "c3"),
            ],
        )
        original = nb.read_bytes()
        report = self.tmpdir / "report_err.jsonl"

        proc = self._run_cli(
            "--single",
            str(nb),
            "--no-write",
            "--strict",
            "--report",
            str(report),
        )
        self.assertEqual(proc.returncode, 1, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
        self.assertEqual(nb.read_bytes(), original)

        lines = [json.loads(line) for line in report.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 1)
        rec = lines[0]
        self.assertEqual(rec["status"], "cell_error")
        self.assertEqual(rec["first_error_cell"], 3)
        self.assertGreaterEqual(rec["n_errors"], 1)
        self.assertIn("ZeroDivisionError", rec["first_error"] or "")

    def test_scaffold_error_fails_in_strict_mode_and_clean_scaffold_clears_outputs(self) -> None:
        # (a) Scaffold exercise com excecao deve falhar sob --strict (exit code 1)
        failing_nb = self._write_nb(
            "scaffold_failing.ipynb",
            [
                _md("# Exercicio com excecao", "m1"),
                _code("raise NotImplementedError('TAREFA DO ALUNO')", "ex1", tags=["exercise"]),
                _code("resultado = 42\nprint(resultado)", "sol1", tags=["solution"]),
            ],
        )
        original_failing = failing_nb.read_bytes()
        report_fail = self.tmpdir / "report_scaffold_fail.jsonl"

        proc_fail = self._run_cli(
            "--single",
            str(failing_nb),
            "--strict",
            "--no-write",
            "--report",
            str(report_fail),
        )
        self.assertEqual(proc_fail.returncode, 1, msg=f"stdout={proc_fail.stdout}\nstderr={proc_fail.stderr}")
        self.assertEqual(failing_nb.read_bytes(), original_failing)

        rec_fail = json.loads(report_fail.read_text(encoding="utf-8").strip())
        self.assertEqual(rec_fail["status"], "cell_error")
        self.assertEqual(rec_fail["first_error_cell"], 2)
        self.assertGreaterEqual(rec_fail["n_errors"], 1)
        self.assertEqual(rec_fail["scaffold_cells"], 1)
        self.assertGreaterEqual(rec_fail["scaffold_errors"], 1)
        self.assertIn("NotImplementedError", rec_fail["first_error"] or "")

        # (b) Scaffold exercise sem excecao passa sob --strict e tem outputs limpos na gravacao
        clean_nb = self._write_nb(
            "scaffold_clean.ipynb",
            [
                _md("# Exercicio limpo", "m1"),
                _code("valor = None\nprint('TAREFA DO ALUNO: calcule valor')", "ex1", tags=["exercise"]),
                _code("resultado = 42\nprint(resultado)", "sol1", tags=["solution"]),
            ],
        )
        report_clean = self.tmpdir / "report_scaffold_clean.jsonl"

        proc_clean = self._run_cli(
            "--single",
            str(clean_nb),
            "--strict",
            "--report",
            str(report_clean),
        )
        self.assertEqual(proc_clean.returncode, 0, msg=f"stdout={proc_clean.stdout}\nstderr={proc_clean.stderr}")

        rec_clean = json.loads(report_clean.read_text(encoding="utf-8").strip())
        self.assertEqual(rec_clean["status"], "ok")
        self.assertEqual(rec_clean["n_errors"], 0)
        self.assertEqual(rec_clean["scaffold_cells"], 1)
        self.assertEqual(rec_clean["scaffold_errors"], 0)

        written = json.loads(clean_nb.read_text(encoding="utf-8"))
        # Exercise scaffold must have outputs and execution_count cleared on write
        self.assertEqual(written["cells"][1]["outputs"], [])
        self.assertIsNone(written["cells"][1]["execution_count"])
        # Solution cell must retain exact stream output and execution_count
        self.assertEqual(written["cells"][2]["execution_count"], 2)
        sol_outputs = written["cells"][2]["outputs"]
        self.assertEqual(len(sol_outputs), 1)
        self.assertEqual(sol_outputs[0]["output_type"], "stream")
        self.assertEqual(sol_outputs[0]["name"], "stdout")
        self.assertEqual("".join(sol_outputs[0]["text"]).strip(), "42")

    def test_non_strict_mode_does_not_write_tracebacks_and_exits_1(self) -> None:
        nb = self._write_nb(
            "non_strict_err.ipynb",
            [
                _md("# Non-strict error test", "m1"),
                _code("1 / 0", "c1"),
                _code("after = 7 * 6\nprint(after)", "c2"),
            ],
        )
        original = nb.read_bytes()
        report = self.tmpdir / "report_non_strict.jsonl"

        # Note: NO --strict and NO --no-write
        proc = self._run_cli("--single", str(nb), "--report", str(report))
        self.assertEqual(proc.returncode, 1, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
        # Neon A11: error tracebacks must NOT be written back to the .ipynb
        self.assertEqual(nb.read_bytes(), original)

        rec = json.loads(report.read_text(encoding="utf-8").strip())
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(rec["n_cells"], 2)
        self.assertEqual(rec["n_errors"], 1)
        self.assertEqual(rec["first_error_cell"], 2)
        self.assertIn("ZeroDivisionError", rec["first_error"] or "")

        # Direct execute_one(..., allow_errors=True, write=True) also leaves file intact
        rec_direct = rn.execute_one(nb, timeout=30, allow_errors=True, write=True)
        self.assertEqual(rec_direct["n_errors"], 1)
        self.assertEqual(nb.read_bytes(), original)

    def test_timeout_produces_cell_timeout_error_with_n_cells_and_exit_1(self) -> None:
        nb = self._write_nb(
            "slow.ipynb",
            [
                _md("# Slow notebook", "m1"),
                _code("import time\ntime.sleep(3)", "c1"),
                _code("x = 1", "c2"),
            ],
        )
        original = nb.read_bytes()
        report = self.tmpdir / "report_timeout.jsonl"

        proc = self._run_cli(
            "--single",
            str(nb),
            "--strict",
            "--timeout",
            "1",
            "--report",
            str(report),
        )
        self.assertEqual(proc.returncode, 1, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")
        self.assertEqual(nb.read_bytes(), original)

        rec = json.loads(report.read_text(encoding="utf-8").strip())
        self.assertEqual(rec["status"], "exception")
        self.assertEqual(rec["n_cells"], 2)
        self.assertEqual(rec["n_errors"], 1)
        self.assertEqual(rec["first_error_cell"], 2)
        self.assertIn("Timeout", rec["first_error"] or "")

    def test_append_and_files_partial_failure(self) -> None:
        nb_ok = self._write_nb("ok.ipynb", [_md("# OK", "m1"), _code("x = 1\nprint(x)", "c1")])
        nb_fail = self._write_nb("fail.ipynb", [_md("# Fail", "m1"), _code("raise ValueError('boom')", "c1")])
        report = self.tmpdir / "combined.jsonl"

        proc1 = self._run_cli("--single", str(nb_ok), "--no-write", "--strict", "--report", str(report))
        self.assertEqual(proc1.returncode, 0, msg=f"stdout={proc1.stdout}\nstderr={proc1.stderr}")

        proc2 = self._run_cli(
            "--files",
            str(nb_ok),
            str(nb_fail),
            "--no-write",
            "--strict",
            "--append",
            "--report",
            str(report),
        )
        self.assertEqual(proc2.returncode, 1, msg=f"stdout={proc2.stdout}\nstderr={proc2.stderr}")

        records = [json.loads(line) for line in report.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["status"], "ok")
        self.assertEqual(records[1]["status"], "ok")
        self.assertEqual(records[2]["status"], "cell_error")
        self.assertIn("ValueError", records[2]["first_error"] or "")

    def test_skip_execution_tag_rejected_and_exception_includes_n_cells(self) -> None:
        nb_skip = self._write_nb(
            "skip_tag.ipynb",
            [
                _md("# Skip tag", "m1"),
                _code("raise RuntimeError('should not be skipped')", "c1", tags=["skip-execution"]),
                _code("x = 1", "c2"),
            ],
        )
        nb_obj_inst = rn.nbformat.read(nb_skip, as_version=4)
        client_inst = rn._ScaffoldTolerantClient(nb_obj_inst, kernel_name="python3")
        self.assertNotEqual(client_inst.skip_cells_with_tag, "skip-execution")
        self.assertEqual(client_inst.skip_cells_with_tag, rn.DISABLED_SKIP_TAG)

        report = self.tmpdir / "report_skip.jsonl"
        proc = self._run_cli("--single", str(nb_skip), "--no-write", "--report", str(report))
        self.assertEqual(proc.returncode, 1, msg=f"stdout={proc.stdout}\nstderr={proc.stderr}")

        rec = json.loads(report.read_text(encoding="utf-8").strip())
        self.assertEqual(rec["status"], "exception")
        self.assertEqual(rec["n_cells"], 2)
        self.assertEqual(rec["first_error_cell"], 2)
        self.assertIn("skip-execution", rec["first_error"] or "")

        # Also verify _ScaffoldTolerantClient itself rejects skip-execution and DISABLED_SKIP_TAG directly
        for forbidden_tag in ("skip-execution", rn.DISABLED_SKIP_TAG):
            nb_obj = rn.nbformat.read(nb_skip, as_version=4)
            nb_obj["cells"][1]["metadata"]["tags"] = [forbidden_tag]
            client = rn._ScaffoldTolerantClient(nb_obj, kernel_name="python3")
            with self.assertRaises(ValueError):
                client.execute()
            nb_forb_path = self._write_nb(
                f"forb_{forbidden_tag}.ipynb",
                [_md("# Forbidden", "m1"), _code("1 / 0", "c1", tags=[forbidden_tag]), _code("x = 1", "c2")],
            )
            rec_forb = rn.execute_one(nb_forb_path, timeout=30, allow_errors=False, write=False)
            self.assertEqual(rec_forb["status"], "exception")
            self.assertEqual(rec_forb["first_error_cell"], 2)
            self.assertIn(forbidden_tag, rec_forb["first_error"] or "")

        # Verify metadata.tags = None (tags: null) is rejected explicitly instead of TypeError in nbclient
        nb_null_tags = _minimal_nb(
            [
                _md("# Null tags", "m1"),
                {"cell_type": "code", "id": "c1", "metadata": {"tags": None}, "execution_count": 1, "outputs": [], "source": "1 / 0"},
            ]
        )
        nb_null_path = self.tmpdir / "null_tags.ipynb"
        nb_null_path.write_text(json.dumps(nb_null_tags, indent=2), encoding="utf-8")
        rec_null = rn.execute_one(nb_null_path, timeout=30, allow_errors=False, write=False)
        self.assertEqual(rec_null["status"], "exception")
        self.assertEqual(rec_null["first_error_cell"], 2)
        self.assertIn("metadata.tags must be a list", rec_null["first_error"] or "")

        # Verify generic exception during client.execute() preserves n_cells in JSONL record
        nb_clean = self._write_nb("clean_exc.ipynb", [_md("# Clean", "m1"), _code("x = 1", "c1"), _code("y = 2", "c2")])
        with mock.patch.object(rn._ScaffoldTolerantClient, "execute", side_effect=RuntimeError("kernel crashed")):
            rec_exc = rn.execute_one(nb_clean, timeout=30, allow_errors=True, write=False)
        self.assertEqual(rec_exc["status"], "exception")
        self.assertEqual(rec_exc["n_cells"], 2)
        self.assertIn("kernel crashed", rec_exc["first_error"] or "")

        # Verify _collect_cell_errors detects unexecuted non-empty code cells when check_unexecuted=True
        fake_unexec_nb = SimpleNamespace(
            cells=[
                SimpleNamespace(cell_type="code", source="x = 1", execution_count=None, metadata={}, outputs=[], get=lambda k, d=None: {}.get(k, d))
            ]
        )
        n_cells, n_errs, _, first_err, first_cell = rn._collect_cell_errors(fake_unexec_nb, check_unexecuted=True)
        self.assertEqual(n_cells, 1)
        self.assertEqual(n_errs, 1)
        self.assertEqual(first_cell, 1)
        self.assertIn("UnexecutedCellError", first_err or "")

        # Empty/invalid tag (e.g. tags=[""]) with pre-existing execution_count=1 must be rejected
        nb_empty_tag = _minimal_nb(
            [
                _md("# Empty tag", "m1"),
                {
                    **_code("1 / 0", "c1", tags=[""]),
                    "execution_count": 1,
                },
            ]
        )
        nb_empty_path = self.tmpdir / "empty_tag.ipynb"
        nb_empty_path.write_text(json.dumps(nb_empty_tag, indent=2), encoding="utf-8")
        rec_empty_tag = rn.execute_one(nb_empty_path, timeout=30, allow_errors=False, write=False)
        self.assertEqual(rec_empty_tag["status"], "exception")
        self.assertEqual(rec_empty_tag["first_error_cell"], 2)
        self.assertIn("invalid empty or non-string tag", rec_empty_tag["first_error"] or "")

        # Even if NotebookClient.async_execute_cell silently skipped a code cell with
        # stale execution_count=1, clearing counts + check_unexecuted=True catches it
        nb_stale_path = self.tmpdir / "stale_skipped.ipynb"
        nb_stale_path.write_text(
            json.dumps(
                _minimal_nb(
                    [
                        _md("# Stale", "m1"),
                        {**_code("x = 1", "c1"), "execution_count": 1},
                    ]
                ),
                indent=2,
            ),
            encoding="utf-8",
        )
        async def _silent_skip(self_client, cell, cell_index, execution_count=None, store_history=True):
            return cell

        with mock.patch.object(rn.NotebookClient, "async_execute_cell", _silent_skip):
            rec_skipped = rn.execute_one(nb_stale_path, timeout=30, allow_errors=False, write=False)
        self.assertEqual(rec_skipped["n_errors"], 1)
        self.assertEqual(rec_skipped["first_error_cell"], 2)
        self.assertIn("UnexecutedCellError", rec_skipped["first_error"] or "")

    def test_strict_mode_aborts_even_with_raises_exception_tag(self) -> None:
        nb_path = self._write_nb(
            "raises_tag.ipynb",
            [
                _md("# Raises-exception tag under --strict", "m1"),
                _code("1 / 0", "c1", tags=["raises-exception"]),
                _code("after = 123\nprint(after)", "c2"),
            ],
        )
        captured_nb = {}
        orig_execute = rn._ScaffoldTolerantClient.execute

        def _spy_execute(self_client, *args, **kwargs):
            captured_nb["nb"] = self_client.nb
            return orig_execute(self_client, *args, **kwargs)

        with mock.patch.object(rn._ScaffoldTolerantClient, "execute", _spy_execute):
            rec = rn.execute_one(nb_path, timeout=30, allow_errors=False, write=False)

        self.assertEqual(rec["status"], "cell_error")
        self.assertEqual(rec["first_error_cell"], 2)
        self.assertIn("ZeroDivisionError", rec["first_error"] or "")
        # Cell 3 must NOT have been executed after cell 2 raised under --strict
        self.assertIsNone(captured_nb["nb"]["cells"][2]["execution_count"])


if __name__ == "__main__":
    unittest.main()
