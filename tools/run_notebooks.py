#!/usr/bin/env python3
"""Execute notebooks and produce a JSONL report.

Usage:
    python3 tools/run_notebooks.py [--module 00-matematica] [--timeout 900]
    python3 tools/run_notebooks.py --single path/to.ipynb [--strict] [--no-write]
    python3 tools/run_notebooks.py --files nb1.ipynb nb2.ipynb [--strict] [--no-write] [--report out.jsonl]

Writes one JSON line per notebook to .nb_run_report.jsonl (or --report) with keys:
  path, status, duration_s, n_cells, n_errors, first_error, first_error_cell.

Exit codes:
  0  all notebooks finished with zero errors
  1  at least one notebook had an error (cell error, execution exception,
     unexecuted code cell, or stored error output)
  2  CLI error (no notebooks found, missing path, invalid arguments, etc.)

Cells tagged `exercise` (without `solution`) are student scaffolds with
`TAREFA DO ALUNO` placeholders. By repo policy every `exercise` scaffold must
execute cleanly without raising exceptions so standard Jupyter/Colab "Run All"
never halts mid-notebook. Under `--strict` (`allow_errors=False`), `nbclient`
aborts immediately on the first failing cell. Without `--strict` (`allow_errors=True`),
`nbclient` continues through the notebook to collect all errors in the report,
never writes error tracebacks back to the `.ipynb` file, and still exits with
code 1 if any notebook had errors.
When writing outputs back to disk (without `--no-write` and with zero errors),
`exercise`-only cells are always saved with `outputs=[]` and `execution_count=None`
(Validator Rules 6(b) and 14).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

try:
    import nbformat
    from nbclient import NotebookClient
    from nbclient.exceptions import CellExecutionError
except ModuleNotFoundError:  # pragma: no cover - allows CLI/discovery without nbclient
    nbformat = None  # type: ignore[assignment]
    NotebookClient = None  # type: ignore[assignment,misc]
    CellExecutionError = Exception  # type: ignore[assignment,misc]


DISABLED_SKIP_TAG = "__disabled_skip_tag__"
FORBIDDEN_CELL_TAGS = frozenset({"skip-execution", DISABLED_SKIP_TAG})
IGNORED_REPO_DIRS = frozenset(
    {
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        "node_modules",
    }
)


def _cell_tags(cell) -> list[str]:
    meta = cell.get("metadata")
    if not isinstance(meta, dict):
        return []
    tags = meta.get("tags")
    if not isinstance(tags, list):
        return []
    return [t for t in tags if isinstance(t, str)]


def _validate_cell_tags(cell, cell_index_1based: int) -> None:
    meta = cell.get("metadata")
    if meta is None:
        return
    if not isinstance(meta, dict):
        raise ValueError(f"cell {cell_index_1based}: cell metadata must be a mapping")
    if "tags" not in meta:
        return
    tags = meta.get("tags")
    if not isinstance(tags, list):
        raise ValueError(f"cell {cell_index_1based}: metadata.tags must be a list")
    for tag in tags:
        if not isinstance(tag, str) or not tag.strip():
            raise ValueError(
                f"cell {cell_index_1based}: invalid empty or non-string tag {tag!r}"
            )
        if tag in FORBIDDEN_CELL_TAGS:
            raise ValueError(
                f"cell {cell_index_1based}: forbidden tag {tag!r} is not allowed"
            )


if NotebookClient is not None:

    class _ScaffoldTolerantClient(NotebookClient):
        """NotebookClient subclass that tracks cell execution and blocks skip-execution.

        Disables nbclient's default `skip-execution` behavior via a forbidden
        sentinel tag (`DISABLED_SKIP_TAG`) and explicitly rejects empty/invalid tags,
        `skip-execution`, and `DISABLED_SKIP_TAG` itself.
        Under strict mode (`allow_errors=False`, `force_raise_errors=True`), errors
        in any cell (including `exercise`-only scaffolds and `raises-exception`)
        abort execution as `CellExecutionError`.
        """

        skip_cells_with_tag = DISABLED_SKIP_TAG
        last_cell_index: int | None = None

        async def async_execute_cell(
            self, cell, cell_index, execution_count=None, store_history=True
        ):
            self.last_cell_index = cell_index
            _validate_cell_tags(cell, cell_index + 1)
            return await super().async_execute_cell(
                cell, cell_index, execution_count=execution_count, store_history=store_history
            )

else:
    _ScaffoldTolerantClient = None  # type: ignore[assignment,misc]


ROOT = Path(__file__).resolve().parents[1]
NB_ROOT = ROOT / "notebooks"
REPORT = ROOT / ".nb_run_report.jsonl"


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def discover(
    module: str | None = None,
    single: str | None = None,
    files: list[str] | None = None,
) -> list[Path]:
    if single is not None:
        p = Path(single).resolve()
        if not p.is_file():
            print(f"path not found: {single}", file=sys.stderr)
            return []
        return [p]
    if files is not None:
        resolved: list[Path] = []
        missing: list[str] = []
        for raw in files:
            p = Path(raw).resolve()
            if not p.is_file():
                missing.append(raw)
            else:
                resolved.append(p)
        if missing:
            for raw in missing:
                print(f"path not found: {raw}", file=sys.stderr)
            return []
        return list(dict.fromkeys(resolved))
    base = NB_ROOT if module is None else NB_ROOT / module
    if not base.exists():
        print(f"path not found: {base}", file=sys.stderr)
        return []
    return sorted(base.rglob("*.ipynb"))


def _is_exercise_only(cell) -> bool:
    """True when cell has tag `exercise` and not `solution`. These hold
    student scaffolds (TAREFA DO ALUNO) and must not have committed outputs."""
    tags = _cell_tags(cell)
    return "exercise" in tags and "solution" not in tags


def _find_unexecuted_code_cells(nb) -> list[int]:
    """Return 1-based indices of non-empty code cells lacking execution_count."""
    unexecuted: list[int] = []
    for idx, c in enumerate(nb.cells, start=1):
        if getattr(c, "cell_type", None) != "code":
            continue
        source = getattr(c, "source", "")
        if isinstance(source, list):
            source_str = "".join(source)
        else:
            source_str = str(source or "")
        if source_str.strip() and getattr(c, "execution_count", None) is None:
            unexecuted.append(idx)
    return unexecuted


def _collect_cell_errors(
    nb,
    *,
    check_unexecuted: bool = False,
) -> tuple[int, int, int, str | None, int | None]:
    """Return (n_cells, n_errors, scaffold_errors, first_error, first_error_cell).

    `n_errors` counts all code cell error outputs (and unexecuted non-empty
    code cells when `check_unexecuted=True`), including `exercise`-only
    scaffolds; `scaffold_errors` tracks the subset that occurred in
    `exercise`-only scaffolds. `first_error_cell` is the 1-based index into
    `nb.cells` (matching validate_notebooks.py).
    """
    n_cells = sum(1 for c in nb.cells if c.cell_type == "code")
    n_errors = 0
    scaffold_errors = 0
    first_error: str | None = None
    first_error_cell: int | None = None
    unexecuted_set = set(_find_unexecuted_code_cells(nb)) if check_unexecuted else set()
    for idx, c in enumerate(nb.cells, start=1):
        if c.cell_type != "code":
            continue
        cell_had_error = False
        for o in c.get("outputs", []) or []:
            if o.get("output_type") == "error":
                n_errors += 1
                cell_had_error = True
                if _is_exercise_only(c):
                    scaffold_errors += 1
                if first_error is None:
                    first_error = f"{o.get('ename')}: {(o.get('evalue') or '')[:200]}"
                    first_error_cell = idx
        if idx in unexecuted_set and not cell_had_error:
            n_errors += 1
            if _is_exercise_only(c):
                scaffold_errors += 1
            if first_error is None:
                first_error = f"UnexecutedCellError: cell {idx} was not executed"
                first_error_cell = idx
    return n_cells, n_errors, scaffold_errors, first_error, first_error_cell


def _require_execution_deps() -> None:
    if nbformat is None or _ScaffoldTolerantClient is None:
        raise ModuleNotFoundError(
            "nbformat and nbclient are required to execute notebooks; "
            "install requirements-base.txt"
        )


def execute_one(
    path: Path,
    timeout: int,
    allow_errors: bool,
    write: bool = True,
) -> dict:
    _require_execution_deps()
    started = time.monotonic()
    rec: dict = {
        "path": _display_path(path),
        "status": "unknown",
        "n_cells": 0,
        "n_errors": 0,
        "first_error": None,
        "first_error_cell": None,
        "scaffold_cells": 0,
        "scaffold_errors": 0,
    }
    nb = None
    n_cells = 0
    n_scaffold = 0
    precheck_error_cell: int | None = None
    client: _ScaffoldTolerantClient | None = None
    try:
        nb = nbformat.read(path, as_version=4)
        n_cells = sum(1 for c in nb.cells if c.cell_type == "code")
        n_scaffold = sum(1 for c in nb.cells if c.cell_type == "code" and _is_exercise_only(c))
        rec["n_cells"] = n_cells
        rec["scaffold_cells"] = n_scaffold

        for idx, cell in enumerate(nb.cells, start=1):
            precheck_error_cell = idx
            _validate_cell_tags(cell, idx)
        precheck_error_cell = None

        # Clear any pre-existing execution_count/outputs on code cells in memory so
        # stale metadata can never mask a silently skipped cell.
        for cell in nb.cells:
            if cell.cell_type == "code":
                cell.execution_count = None
                cell.outputs = []

        client = _ScaffoldTolerantClient(
            nb,
            timeout=timeout,
            kernel_name="python3",
            allow_errors=allow_errors,
            force_raise_errors=not allow_errors,
            resources={"metadata": {"path": str(path.parent)}},
        )
        client.execute()

        # Count errors first (before we clear scaffold outputs below).
        n_cells, n_errors, scaffold_errors, first_error, first_error_cell = _collect_cell_errors(
            nb, check_unexecuted=True
        )

        if write and n_errors == 0:
            # Scaffold cells must render clean on GitHub: erase any outputs and
            # execution_count we picked up during the run. We still ran them so
            # downstream solution cells could see whatever variables the scaffold
            # legitimately defines (e.g. `fractions = [...]`).
            for cell in nb.cells:
                if cell.cell_type == "code" and _is_exercise_only(cell):
                    cell.outputs = []
                    cell.execution_count = None

            nbformat.write(nb, path)

        rec.update(
            status="ok",
            n_cells=n_cells,
            n_errors=n_errors,
            first_error=first_error,
            first_error_cell=first_error_cell,
            scaffold_cells=n_scaffold,
            scaffold_errors=scaffold_errors,
        )
    except CellExecutionError as exc:
        n_errors = 0
        scaffold_errors = 0
        first_error = None
        first_error_cell = None
        if nb is not None:
            n_cells, n_errors, scaffold_errors, first_error, first_error_cell = _collect_cell_errors(nb)
        if first_error_cell is None and client is not None and client.last_cell_index is not None:
            first_error_cell = client.last_cell_index + 1
        if n_errors == 0:
            n_errors = 1
            if (
                nb is not None
                and client is not None
                and client.last_cell_index is not None
                and 0 <= client.last_cell_index < len(nb.cells)
                and _is_exercise_only(nb.cells[client.last_cell_index])
            ):
                scaffold_errors = max(scaffold_errors, 1)
        if first_error is None:
            ename = getattr(exc, "ename", None)
            evalue = getattr(exc, "evalue", None)
            if ename:
                first_error = f"{ename}: {str(evalue or '')[:200]}"
            else:
                first_error = str(exc)[:500]
        rec.update(
            status="cell_error",
            n_cells=n_cells,
            n_errors=n_errors,
            first_error=first_error,
            first_error_cell=first_error_cell,
            scaffold_cells=n_scaffold,
            scaffold_errors=scaffold_errors,
        )
    except Exception as exc:
        first_error_cell = (
            client.last_cell_index + 1
            if client is not None and client.last_cell_index is not None
            else precheck_error_cell
        )
        rec.update(
            status="exception",
            n_cells=n_cells,
            n_errors=1,
            first_error=f"{type(exc).__name__}: {exc}"[:500],
            first_error_cell=first_error_cell,
            scaffold_cells=n_scaffold,
            traceback=traceback.format_exc(limit=4),
        )
    rec["duration_s"] = round(time.monotonic() - started, 2)
    return rec


def _record_is_failure(rec: dict) -> bool:
    if rec.get("status") != "ok":
        return True
    return bool((rec.get("n_errors") or 0) or (rec.get("scaffold_errors") or 0))


def _paths_collide(a: Path, b: Path) -> bool:
    """Return True if two paths refer to the same file (resolved, symlink, or hardlink)."""
    if a.resolve() == b.resolve():
        return True
    if a.exists() and b.exists():
        try:
            return os.path.samefile(a, b)
        except OSError:
            return False
    return False


def _iter_ipynb_under(base: Path) -> list[Path]:
    if not base.exists():
        return []
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_REPO_DIRS)
        for fname in sorted(filenames):
            if fname.endswith(".ipynb"):
                found.append(Path(dirpath) / fname)
    return found


def _all_repo_notebooks() -> list[Path]:
    return list(dict.fromkeys([*_iter_ipynb_under(ROOT), *_iter_ipynb_under(NB_ROOT)]))


def main() -> int:
    ap = argparse.ArgumentParser(description="Execute notebooks and produce a JSONL report.")
    target = ap.add_mutually_exclusive_group()
    target.add_argument("--module", help="restrict to module subdir, e.g. 00-matematica")
    target.add_argument("--single", help="run a single notebook path")
    target.add_argument(
        "--files",
        nargs="+",
        metavar="PATH",
        help="explicit list of notebook paths to execute",
    )
    ap.add_argument("--timeout", type=int, default=900, help="per-cell timeout seconds")
    ap.add_argument(
        "--strict",
        action="store_true",
        help="abort nbclient on the first failing cell instead of continuing through the notebook",
    )
    ap.add_argument(
        "--no-write",
        action="store_true",
        help="execute notebooks in memory without writing outputs back to .ipynb files",
    )
    ap.add_argument(
        "--report",
        default=None,
        help="output JSONL report path (default: .nb_run_report.jsonl)",
    )
    ap.add_argument("--append", action="store_true", help="append to existing report")
    args = ap.parse_args()

    paths = discover(args.module, args.single, args.files)
    if not paths:
        print("no notebooks found", file=sys.stderr)
        return 2

    report_path = REPORT if args.report is None else Path(args.report)
    collision_targets = list(dict.fromkeys([*paths, *_all_repo_notebooks()]))
    for p in collision_targets:
        if _paths_collide(report_path, p):
            print(
                f"error: --report path ({report_path}) collides with repository notebook ({_display_path(p)})",
                file=sys.stderr,
            )
            return 2

    try:
        _require_execution_deps()
    except ModuleNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report_path.parent.mkdir(parents=True, exist_ok=True)

    failed_notebooks: list[str] = []
    mode = "a" if args.append else "w"
    with report_path.open(mode, encoding="utf-8") as fh:
        for p in paths:
            print(f">> {_display_path(p)}", flush=True)
            rec = execute_one(
                p,
                timeout=args.timeout,
                allow_errors=not args.strict,
                write=not args.no_write,
            )
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if rec["status"] == "ok" and (rec.get("n_errors") or 0) == 0:
                tag = "OK"
            elif rec["status"] == "ok":
                tag = "ERRORS"
            else:
                tag = rec["status"].upper()
            parts: list[str] = []
            if rec.get("n_errors"):
                parts.append(f"errors={rec['n_errors']}")
            if rec.get("first_error_cell") is not None:
                parts.append(f"cell={rec['first_error_cell']}")
            if rec.get("first_error"):
                parts.append(f"first={rec['first_error']!r}")
            extra = ("  " + "  ".join(parts)) if parts else ""
            print(f"   {tag}  ({rec['duration_s']}s){extra}", flush=True)
            if _record_is_failure(rec):
                detail = rec["path"]
                if rec.get("first_error_cell") is not None:
                    detail += f" (cell {rec['first_error_cell']}: {rec.get('first_error')})"
                elif rec.get("first_error"):
                    detail += f" ({rec.get('first_error')})"
                failed_notebooks.append(detail)

    if failed_notebooks:
        prefix = "--strict: " if args.strict else ""
        print(
            f"\n{prefix}{len(failed_notebooks)} notebook(s) with errors:",
            file=sys.stderr,
        )
        for item in failed_notebooks:
            print(f"  - {item}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
