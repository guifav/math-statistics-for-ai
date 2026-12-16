"""Comprehensive unit tests for tools/validate_notebooks.py (all 23 rules)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import validate_notebooks as vn  # noqa: E402


def _md_cell(source: str, cell_id: str = "md-1", tags: list[str] | None = None, **extra) -> dict:
    cell: dict = {
        "cell_type": "markdown",
        "id": cell_id,
        "metadata": {"tags": tags} if tags is not None else {},
        "source": source,
    }
    cell.update(extra)
    return cell


def _code_cell(
    source: str,
    cell_id: str = "code-1",
    execution_count: int | None = 1,
    outputs: list | None = None,
    tags: list[str] | None = None,
    **extra,
) -> dict:
    cell: dict = {
        "cell_type": "code",
        "id": cell_id,
        "metadata": {"tags": tags} if tags is not None else {},
        "execution_count": execution_count,
        "outputs": outputs if outputs is not None else [],
        "source": source,
    }
    cell.update(extra)
    return cell


def _raw_cell(source: str, cell_id: str = "raw-1", **extra) -> dict:
    cell: dict = {
        "cell_type": "raw",
        "id": cell_id,
        "metadata": {},
        "source": source,
    }
    cell.update(extra)
    return cell


def _header_cell(cell_id: str = "header-0") -> dict:
    return _md_cell(f"{vn.HEADER_MARKER}\n# Aula Exemplo\n\nResumo do conteudo.", cell_id=cell_id)


def _base_notebook(
    cells: list[dict] | None = None,
    *,
    nbformat: int = 4,
    nbformat_minor: int = 5,
    metadata: dict | None = None,
) -> dict:
    if metadata is None:
        metadata = {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "course_title": "Aula Exemplo",
            "course_description": "Descricao curta da aula.",
        }
    if cells is None:
        cells = [_header_cell(), _code_cell("x = 1 + 1\nprint(x)", cell_id="code-1", execution_count=1)]
    return {
        "nbformat": nbformat,
        "nbformat_minor": nbformat_minor,
        "metadata": metadata,
        "cells": cells,
    }


def _write_min_catalog(root: Path, arquivos: list[str]) -> None:
    catalog = {
        "versao": 1,
        "modulos": [{"id": "00", "titulo": "Matemática", "pasta": "notebooks/00-matematica"}],
        "notebooks": [
            {
                "arquivo": rel,
                "modulo": "00",
                "tempo_estimado_horas": [2, 4],
                "tempo_origem": "estimativa",
                "pre_requisitos": [],
                "pre_requisitos_origem": "sequencia",
            }
            for rel in arquivos
        ],
    }
    (root / "notebooks" / vn.CATALOG_NAME).write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")


class ValidateNotebooksTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self._tmpdir.name)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _write_nb(self, nb: dict | str, name: str = "sample.ipynb") -> Path:
        path = self.tmpdir / name
        if isinstance(nb, str):
            path.write_text(nb, encoding="utf-8")
        else:
            path.write_text(json.dumps(nb, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def _validate(
        self,
        nb: dict | str,
        *,
        notebook_names: set[str] | None = None,
        name: str = "sample.ipynb",
    ) -> list[str]:
        path = self._write_nb(nb, name=name)
        names = {name} if notebook_names is None else notebook_names
        return vn.validate_notebook(path, names)

    # ------------------------------------------------------------------
    # Baseline & Structural checks
    # ------------------------------------------------------------------
    def test_valid_minimal_notebook_passes(self) -> None:
        self.assertEqual(self._validate(_base_notebook()), [])

    def test_invalid_json_rejected(self) -> None:
        errors = self._validate("{not valid json")
        self.assertEqual(len(errors), 1)
        self.assertIn("invalid JSON", errors[0])

    def test_empty_cells_rejected(self) -> None:
        errors = self._validate(_base_notebook(cells=[]))
        self.assertTrue(any("notebook has no cells" in e for e in errors))

    def test_missing_kernelspec_rejected(self) -> None:
        nb = _base_notebook()
        del nb["metadata"]["kernelspec"]
        errors = self._validate(nb)
        self.assertTrue(any("missing kernelspec metadata" in e for e in errors))

    def test_missing_header_marker_rejected(self) -> None:
        nb = _base_notebook(cells=[_md_cell("# Titulo sem marker", cell_id="h0")])
        errors = self._validate(nb)
        self.assertTrue(any("first cell must be the standardized notebook header" in e for e in errors))

    def test_first_cell_code_rejected_as_header(self) -> None:
        nb = _base_notebook(cells=[_code_cell(f"# {vn.HEADER_MARKER}\nx = 1", cell_id="c0", execution_count=1)])
        errors = self._validate(nb)
        self.assertTrue(any("first cell must be the standardized notebook header" in e for e in errors))

    def test_missing_course_title_or_description_rejected(self) -> None:
        for missing_key in ("course_title", "course_description"):
            with self.subTest(missing=missing_key):
                nb = _base_notebook()
                del nb["metadata"][missing_key]
                errors = self._validate(nb)
                self.assertTrue(any("missing course title/description metadata" in e for e in errors))

    def test_legacy_placeholder_rejected(self) -> None:
        nb = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(f"# {vn.LEGACY_PLACEHOLDER}: implementar\nx = 1", cell_id="c1", execution_count=1),
            ]
        )
        errors = self._validate(nb)
        self.assertTrue(any("legacy placeholder" in e for e in errors))

    def test_temp_session_path_and_legacy_workdir_rejected(self) -> None:
        for bad in (f"path = '{vn.TEMP_SESSION_PATH}data.csv'", f"root = '{vn.LEGACY_WORKDIR}/nb'"):
            with self.subTest(bad=bad):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(bad, cell_id="c1", execution_count=1)]
                )
                errors = self._validate(nb)
                self.assertTrue(any("temporary generation path" in e for e in errors))

    def test_notebook_reference_existing_vs_missing(self) -> None:
        nb_ok = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("Veja tambem 0_2_algebra_linear_vetores.ipynb para detalhes.", cell_id="m1"),
                _code_cell("x = 1", cell_id="c1", execution_count=1),
            ]
        )
        self.assertEqual(
            self._validate(nb_ok, notebook_names={"sample.ipynb", "0_2_algebra_linear_vetores.ipynb"}),
            [],
        )

        nb_bad = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("Veja tambem inexistente_99.ipynb para detalhes.", cell_id="m1"),
                _code_cell("x = 1", cell_id="c1", execution_count=1),
            ]
        )
        errors = self._validate(nb_bad, notebook_names={"sample.ipynb"})
        self.assertTrue(any("references missing notebook inexistente_99.ipynb" in e for e in errors))

    def test_notebook_relative_subdir_references_and_urls(self) -> None:
        sub_dir = self.tmpdir / "00-matematica"
        sub_dir.mkdir()
        target_nb = sub_dir / "0_2_alvo.ipynb"
        target_nb.write_text(json.dumps(_base_notebook()), encoding="utf-8")

        # Broken relative link with subdirectory + intermediate dot, accent, or leading hyphen
        for bad_rel in (
            "../ERRADO/0_2_alvo.ipynb",
            "../ERRADO/a.v2.ipynb",
            "../ERRADO/á.v2.ipynb",
            "../ERRADO/-a.v2.ipynb",
        ):
            with self.subTest(bad_rel=bad_rel):
                nb_broken_rel = _base_notebook(
                    cells=[
                        _header_cell(),
                        _md_cell(f"Veja [link]({bad_rel}) para detalhes.", cell_id="m1"),
                        _code_cell("x = 1", cell_id="c1", execution_count=1),
                    ]
                )
                errors = self._validate(
                    nb_broken_rel,
                    notebook_names={"sample.ipynb", "0_2_alvo.ipynb"},
                )
                self.assertTrue(
                    any(f"references missing notebook {bad_rel}" in e for e in errors),
                    errors,
                )

        # Valid relative link with subdirectory + external URL with .ipynb
        nb_valid_rel = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell(
                    "Veja [alvo](00-matematica/0_2_alvo.ipynb) e "
                    "[Colab](https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/notebooks/00-matematica/outro.ipynb).",
                    cell_id="m1",
                ),
                _code_cell("x = 1", cell_id="c1", execution_count=1),
            ]
        )
        self.assertEqual(
            self._validate(nb_valid_rel, notebook_names={"sample.ipynb", "0_2_alvo.ipynb"}),
            [],
        )

    def test_python_syntax_error_and_magic_bypass(self) -> None:
        for bad_src in (
            "def quebrada(:\n    pass",
            "%%time\nx =",
            "%matplotlib inline\ndef broken(:",
            "!echo ok\nx = (",
            "%matplotlib inline\nbroken( = !ls",
            "# files = !ls \\\nx =",
        ):
            with self.subTest(bad_src=bad_src):
                nb_bad = _base_notebook(
                    cells=[_header_cell(), _code_cell(bad_src, cell_id="c1", execution_count=1)]
                )
                errors = self._validate(nb_bad)
                self.assertTrue(
                    any("Python syntax error" in e for e in errors),
                    f"Expected syntax error for {bad_src!r}, got {errors}",
                )

        for ok_src in (
            "%matplotlib inline\n!echo ok",
            "%%bash\ndef not_python(:\necho ok",
            "%%time\nx = 1 + 2\nprint(x)",
            "%matplotlib inline\nfiles = !ls\nprint(files)",
            "%matplotlib inline\nfiles = %pwd\nprint(files)",
            "%matplotlib inline\na, b = !echo hi\nprint(a, b)",
            "%matplotlib inline\nfiles = !ls \\\n  | head\nprint(files)",
            "!echo a \\\n  && echo b\nx = 1",
            '%matplotlib inline\nlog("a=%s", 1)',
        ):
            with self.subTest(ok_src=ok_src):
                nb_magic = _base_notebook(
                    cells=[_header_cell(), _code_cell(ok_src, cell_id="c1", execution_count=1)]
                )
                self.assertEqual(self._validate(nb_magic), [])

        # Line magic must not bypass Rule 20(b) either
        nb_magic_const = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell('%matplotlib inline\nprint("placeholder")', cell_id="c1", execution_count=1),
            ]
        )
        self.assertTrue(
            any("only constant print()" in e for e in self._validate(nb_magic_const))
        )

    # ------------------------------------------------------------------
    # Rule 1: consecutive duplicate markdown cells
    # ------------------------------------------------------------------
    def test_rule1_consecutive_duplicate_markdown(self) -> None:
        nb_dup = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("## Secao A\n\nTexto repetido.", cell_id="m1"),
                _md_cell("## Secao A\n\nTexto repetido.", cell_id="m2"),
            ]
        )
        errors = self._validate(nb_dup)
        self.assertTrue(any("consecutive duplicate markdown cell" in e for e in errors))

        nb_separated = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("## Secao A\n\nTexto repetido.", cell_id="m1"),
                _code_cell("x = 1", cell_id="c1", execution_count=1),
                _md_cell("## Secao A\n\nTexto repetido.", cell_id="m2"),
            ]
        )
        self.assertEqual(self._validate(nb_separated), [])

    # ------------------------------------------------------------------
    # Rule 2: comment-only code cell
    # ------------------------------------------------------------------
    def test_rule2_comment_only_code_cell(self) -> None:
        commented_code = "# import numpy as np\n# x = np.arange(10)\n# print(x)"
        nb_bad = _base_notebook(
            cells=[_header_cell(), _code_cell(commented_code, cell_id="c1", execution_count=1)]
        )
        errors = self._validate(nb_bad)
        self.assertTrue(any("code cell appears to contain only comments" in e for e in errors))

        long_comment = "# " + ("a" * 85) + "\n# segunda linha\n# terceira linha"
        nb_long = _base_notebook(
            cells=[_header_cell(), _code_cell(long_comment, cell_id="c1", execution_count=1)]
        )
        self.assertTrue(any("only comments" in e for e in self._validate(nb_long)))

        short_section_marker = "# Configuracao inicial\n# Bloco auxiliar"
        nb_short = _base_notebook(
            cells=[_header_cell(), _code_cell(short_section_marker, cell_id="c1", execution_count=1)]
        )
        self.assertEqual(self._validate(nb_short), [])

        prose_three_lines = "# Secao de parametros\n# Ajuste conforme o experimento\n# Fim das notas"
        nb_prose = _base_notebook(
            cells=[_header_cell(), _code_cell(prose_three_lines, cell_id="c1", execution_count=1)]
        )
        self.assertEqual(self._validate(nb_prose), [])

    # ------------------------------------------------------------------
    # Rule 3: solution stub
    # ------------------------------------------------------------------
    def test_rule3_solution_stub_vs_real_solution(self) -> None:
        for stub_src in (
            "",
            "   \n\t ",
            "# Solucao\npass",
            "return ...",
            "print('ok')",
            "# solucao\n...",
        ):
            with self.subTest(stub=stub_src):
                nb_stub = _base_notebook(
                    cells=[
                        _header_cell(),
                        _code_cell(
                            "# TAREFA DO ALUNO\nx = None",
                            cell_id="ex1",
                            execution_count=None,
                            tags=["exercise"],
                        ),
                        _code_cell(stub_src, cell_id="sol1", execution_count=2, tags=["solution"]),
                    ]
                )
                errors = self._validate(nb_stub)
                self.assertTrue(any("solution cell appears to be empty/stub" in e for e in errors))

        # Empty solution cell with execution_count=None is caught by both Rule 3 and Rule 14
        nb_empty_none = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "# TAREFA DO ALUNO\nx = None",
                    cell_id="ex1",
                    execution_count=None,
                    tags=["exercise"],
                ),
                _code_cell("", cell_id="sol1", execution_count=None, tags=["solution"]),
            ]
        )
        errors_empty_none = self._validate(nb_empty_none)
        self.assertTrue(any("solution cell appears to be empty/stub" in e for e in errors_empty_none))
        self.assertTrue(any("code cell without execution_count" in e for e in errors_empty_none))

        nb_real = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "# TAREFA DO ALUNO\nx = None",
                    cell_id="ex1",
                    execution_count=None,
                    tags=["exercise"],
                ),
                _code_cell("x = sum(range(10))\nprint(x)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_real), [])

    # ------------------------------------------------------------------
    # Rule 4: generic placeholders
    # ------------------------------------------------------------------
    def test_rule4_generic_placeholder_code_and_markdown_vs_exercise(self) -> None:
        nb_code = _base_notebook(
            cells=[_header_cell(), _code_cell("# seu codigo aqui\nx = 1", cell_id="c1", execution_count=1)]
        )
        self.assertTrue(any("generic placeholder" in e for e in self._validate(nb_code)))

        nb_short_md = _base_notebook(
            cells=[_header_cell(), _md_cell("Escreva sua resposta aqui.", cell_id="m1")]
        )
        self.assertTrue(any("generic placeholder" in e for e in self._validate(nb_short_md)))

        nb_long_md = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell(
                    "Linha 1: explicacao didatica sobre refatoracao.\n"
                    "Linha 2: o seu codigo pode ser otimizado com vetorizacao.\n"
                    "Linha 3: compare os tempos no exemplo a seguir.",
                    cell_id="m1",
                ),
                _code_cell("x = 1", cell_id="c-tail", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_long_md), [])

        nb_exercise = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "x = None  # sua resposta aqui",
                    cell_id="ex1",
                    execution_count=None,
                    tags=["exercise"],
                ),
                _code_cell("x = 42\nprint(x)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_exercise), [])

    # ------------------------------------------------------------------
    # Rule 5: exercise -> solution completeness within 3 cells
    # ------------------------------------------------------------------
    def test_rule5_exercise_solution_completeness(self) -> None:
        # Solution within 3 cells after exercise -> passes
        nb_ok = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("# TAREFA DO ALUNO\na = None", cell_id="ex1", execution_count=None, tags=["exercise"]),
                _md_cell("Dica 1", cell_id="m1"),
                _md_cell("Dica 2", cell_id="m2"),
                _code_cell("a = 10\nprint(a)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_ok), [])

        # Solution 4 cells after exercise -> fails
        nb_far = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("# TAREFA DO ALUNO\na = None", cell_id="ex1", execution_count=None, tags=["exercise"]),
                _md_cell("Dica 1", cell_id="m1"),
                _md_cell("Dica 2", cell_id="m2"),
                _md_cell("Dica 3", cell_id="m3"),
                _code_cell("a = 10\nprint(a)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        errors = self._validate(nb_far)
        self.assertTrue(any("no adjacent 'solution' cell" in e for e in errors))

        # Combined exercise+solution tag in same cell -> forbidden by Rules 5 & 19
        nb_same = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("a = 10\nprint(a)", cell_id="exsol1", execution_count=1, tags=["exercise", "solution"]),
            ]
        )
        errors_same = self._validate(nb_same)
        self.assertTrue(any("must not carry both 'exercise' and 'solution' tags" in e for e in errors_same))
        self.assertTrue(any("no adjacent 'solution' cell" in e for e in errors_same))

    # ------------------------------------------------------------------
    # Rule 6: valid cell id in nbformat 4.5, error outputs, scaffold outputs
    # ------------------------------------------------------------------
    def test_rule6_cell_ids_and_outputs(self) -> None:
        # Missing or invalid cell id in nbformat 4.5
        nb_bad_id = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("x = 1", cell_id="bad id!", execution_count=1),
            ],
            nbformat=4,
            nbformat_minor=5,
        )
        self.assertTrue(any("invalid cell id" in e for e in self._validate(nb_bad_id)))

        nb_missing_id = _base_notebook(
            cells=[_header_cell(), _code_cell("x = 1", cell_id="", execution_count=1)],
            nbformat=4,
            nbformat_minor=5,
        )
        self.assertTrue(any("invalid cell id" in e for e in self._validate(nb_missing_id)))

        # Duplicate cell id and >64 char cell id rejected in nbformat 4.5
        nb_dup_id = _base_notebook(
            cells=[
                _header_cell(cell_id="same-id"),
                _code_cell("x = 1", cell_id="same-id", execution_count=1),
            ],
            nbformat=4,
            nbformat_minor=5,
        )
        self.assertTrue(any("duplicate cell id 'same-id'" in e for e in self._validate(nb_dup_id)))

        nb_long_id = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("x = 1", cell_id="a" * 65, execution_count=1),
            ],
            nbformat=4,
            nbformat_minor=5,
        )
        self.assertTrue(any("invalid cell id" in e for e in self._validate(nb_long_id)))

        nb_newline_id = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("x = 1", cell_id=("a" * 64) + "\n", execution_count=1),
            ],
            nbformat=4,
            nbformat_minor=5,
        )
        self.assertTrue(any("invalid cell id" in e for e in self._validate(nb_newline_id)))

        nb_exact_64_id = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("x = 1", cell_id="a" * 64, execution_count=1),
            ],
            nbformat=4,
            nbformat_minor=5,
        )
        self.assertEqual(self._validate(nb_exact_64_id), [])

        # nbformat 4.4 does not require cell ids
        nb_v44 = _base_notebook(nbformat=4, nbformat_minor=4)
        for c in nb_v44["cells"]:
            c.pop("id", None)
        self.assertEqual(self._validate(nb_v44), [])

        # Error output forbidden
        nb_err_out = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "x = 1",
                    cell_id="c1",
                    execution_count=1,
                    outputs=[{"output_type": "error", "ename": "ZeroDivisionError", "evalue": "division by zero"}],
                ),
            ]
        )
        self.assertTrue(any("committed output contains error (ZeroDivisionError)" in e for e in self._validate(nb_err_out)))

        # Outputs forbidden on exercise-only scaffold
        nb_scaffold_out = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "# TAREFA DO ALUNO\nx = None",
                    cell_id="ex1",
                    execution_count=None,
                    outputs=[{"output_type": "stream", "name": "stdout", "text": ["hi\n"]}],
                    tags=["exercise"],
                ),
                _code_cell("x = 2\nprint(x)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertTrue(any("exercise-only scaffold must not carry outputs" in e for e in self._validate(nb_scaffold_out)))

    # ------------------------------------------------------------------
    # Rule 7: markdown with raw Python without fence
    # ------------------------------------------------------------------
    def test_rule7_markdown_raw_python_without_fence(self) -> None:
        raw_py_md = "import math\ndef area(r):\n    return math.pi * r * r\nprint(area(2))"
        nb_bad = _base_notebook(cells=[_header_cell(), _md_cell(raw_py_md, cell_id="m1")])
        self.assertTrue(any("markdown cell contains raw Python code without a fence" in e for e in self._validate(nb_bad)))

        fenced_py_md = "```python\nimport math\ndef area(r):\n    return math.pi * r * r\nprint(area(2))\n```"
        nb_ok = _base_notebook(
            cells=[_header_cell(), _md_cell(fenced_py_md, cell_id="m1"), _code_cell("x = 1", cell_id="c-tail", execution_count=1)]
        )
        self.assertEqual(self._validate(nb_ok), [])

    # ------------------------------------------------------------------
    # Rules 8, 9, 10, 11: markdown newline-stripping fingerprints
    # ------------------------------------------------------------------
    def test_rule8_collapsed_heading(self) -> None:
        nb_bad = _base_notebook(
            cells=[_header_cell(), _md_cell("## Introducao geralEste texto ficou colado", cell_id="m1")]
        )
        self.assertTrue(any("heading is glued to content" in e for e in self._validate(nb_bad)))

        nb_ok = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("## Introducao geral\n\nEste texto esta separado.", cell_id="m1"),
                _code_cell("x = 1", cell_id="c-tail", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_ok), [])

        # Tilde fence containing '# headingLikeText' must not trigger Rule 8
        nb_tilde = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("~~~python\n# Introducao geralComCamel\n~~~", cell_id="m1"),
                _code_cell("x = 1", cell_id="c-tail", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_tilde), [])

    def test_rule9_glued_fence_opener(self) -> None:
        nb_glued_lang = _base_notebook(
            cells=[_header_cell(), _md_cell("```pythonimport math\nprint(math.pi)\n```", cell_id="m1")]
        )
        self.assertTrue(any("fenced code block opener is glued" in e for e in self._validate(nb_glued_lang)))

        nb_glued_comment = _base_notebook(
            cells=[_header_cell(), _md_cell("```# passo 1)# passo 2\nx = 1\n```", cell_id="m1")]
        )
        self.assertTrue(any("multiple `#` comments glued" in e for e in self._validate(nb_glued_comment)))

        nb_ok = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("```python\n# passo 1\nx = 1\n```", cell_id="m1"),
                _code_cell("x = 1", cell_id="c-tail", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_ok), [])

    def test_rule10_fence_inner_body_corruption(self) -> None:
        bad_bodies = [
            ("x = 1)# comentario colado", "comments glued without a newline"),
            ("y.std()X_train = 1", "`)X_identifier` glued"),
            ("# testey_normalized = 1", "comment word glued to underscore identifier"),
            ("# importaresultado = B", "ambiguous word-glued-to-variable"),
            ("# matricialA @ B", "lowercase-Upper boundary glued to operator"),
            ("sempreif x > 0:", "word glued to Python keyword"),
        ]
        for body_line, expected_msg in bad_bodies:
            with self.subTest(body_line=body_line):
                nb = _base_notebook(
                    cells=[_header_cell(), _md_cell(f"```python\n{body_line}\n```", cell_id="m1")]
                )
                errors = self._validate(nb)
                self.assertTrue(any(expected_msg in e for e in errors), f"Expected {expected_msg!r} in {errors}")

        clean_fence = "```python\n# comentario limpo\nquery_vec = [1, 2]\nif query_vec:\n    print(query_vec)\n```"
        self.assertEqual(
            self._validate(
                _base_notebook(
                    cells=[_header_cell(), _md_cell(clean_fence, cell_id="m1"), _code_cell("x = 1", cell_id="c-tail", execution_count=1)]
                )
            ),
            [],
        )

    def test_rule11_bullet_glued_outside_fence(self) -> None:
        nb_bad = _base_notebook(
            cells=[_header_cell(), _md_cell("Veja a aula (BPTT)- **5A_1** para revisar.", cell_id="m1")]
        )
        self.assertTrue(any("bullet item glued to prior content" in e for e in self._validate(nb_bad)))

        nb_checkbox = _base_notebook(
            cells=[_header_cell(), _md_cell("Verificou os dados?- [ ] conferir nulos", cell_id="m1")]
        )
        self.assertTrue(any("bullet item glued to prior content" in e for e in self._validate(nb_checkbox)))

        # Math expression with spaces around dash is safe
        nb_math = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("A integral vale F(5) - F(2) no intervalo.", cell_id="m1"),
                _code_cell("x = 1", cell_id="c-tail", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_math), [])

        # Tilde fence containing glued dash pattern must not trigger Rule 11
        nb_tilde = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("~~~\nfoo)- bar\n~~~", cell_id="m1"),
                _code_cell("x = 1", cell_id="c-tail", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_tilde), [])

    # ------------------------------------------------------------------
    # Rules 12 & 13: collapsed code cell & glued statements in code
    # ------------------------------------------------------------------
    def test_rule12_collapsed_single_line_comment_code(self) -> None:
        collapsed = "# " + ("setup inicial com configuracao de parametros " * 2) + "x = 1 # print(x)"
        self.assertGreater(len(collapsed), 100)
        nb_bad = _base_notebook(
            cells=[_header_cell(), _code_cell(collapsed, cell_id="c1", execution_count=1)]
        )
        self.assertTrue(any("code cell collapsed into a single comment line" in e for e in self._validate(nb_bad)))

        nb_ok = _base_notebook(
            cells=[_header_cell(), _code_cell("# Bloco curto de secao", cell_id="c1", execution_count=1)]
        )
        self.assertEqual(self._validate(nb_ok), [])

    def test_rule13_glued_print_and_comment_after_word(self) -> None:
        nb_print = _base_notebook(
            cells=[_header_cell(), _code_cell("foo()print(1)", cell_id="c1", execution_count=1)]
        )
        self.assertTrue(any("code line has `)print(` glued" in e for e in self._validate(nb_print)))

        nb_comment = _base_notebook(
            cells=[_header_cell(), _code_cell("valor = 1\nresultado# Comentario colado", cell_id="c1", execution_count=1)]
        )
        self.assertTrue(any("code line has comment glued after word" in e for e in self._validate(nb_comment)))

        nb_inner_comment = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("# Estatistica descritiva# Calcule a media\nmedia = 1", cell_id="c1", execution_count=1),
            ]
        )
        self.assertTrue(any("code line has comment glued after word" in e for e in self._validate(nb_inner_comment)))

        nb_ok = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("valor = 1  # Comentario separado\nprint(valor)", cell_id="c1", execution_count=1),
                _code_cell('url = "https://example.com/docs#Overview"\n# Veja https://example.com/docs#Overview\nprint(url)', cell_id="c2", execution_count=2),
                _code_cell("# Código em C# e F# com item #1\nx = 1", cell_id="c3", execution_count=3),
            ]
        )
        self.assertEqual(self._validate(nb_ok), [])

    # ------------------------------------------------------------------
    # Rule 14: execution_count hygiene
    # ------------------------------------------------------------------
    def test_rule14_execution_count_sequence_and_scaffolds(self) -> None:
        # Clean sequence: cell 1 (ec=1), empty code cell (skipped), scaffold (ec=None, consumes 2), solution (ec=3)
        nb_ok = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("a = 1", cell_id="c1", execution_count=1),
                _code_cell("   ", cell_id="c_empty", execution_count=None),
                _code_cell("# TAREFA DO ALUNO\nb = None", cell_id="ex1", execution_count=None, tags=["exercise"]),
                _code_cell("b = a + 1\nprint(b)", cell_id="sol1", execution_count=3, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_ok), [])

        # Out-of-order execution_count
        nb_gap = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("a = 1", cell_id="c1", execution_count=1),
                _code_cell("b = 2", cell_id="c2", execution_count=4),
            ]
        )
        self.assertTrue(any("execution_count 4 != expected 2" in e for e in self._validate(nb_gap)))

        # Non-scaffold missing execution_count
        nb_none = _base_notebook(
            cells=[_header_cell(), _code_cell("a = 1", cell_id="c1", execution_count=None)]
        )
        self.assertTrue(any("code cell without execution_count" in e for e in self._validate(nb_none)))

        # Scaffold with execution_count set -> rejected
        nb_scaffold_ec = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("# TAREFA DO ALUNO\nb = None", cell_id="ex1", execution_count=1, tags=["exercise"]),
                _code_cell("b = 2\nprint(b)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertTrue(any("exercise scaffold must not carry execution_count" in e for e in self._validate(nb_scaffold_ec)))

    # ------------------------------------------------------------------
    # Rule 15: TAREFA DO ALUNO text corruption leaks
    # ------------------------------------------------------------------
    def test_rule15_tarefa_do_aluno_leaks_and_multiline_false_positive(self) -> None:
        bad_texts = [
            "Revise TAREFA DO ALUNOS os exemplos.",
            "Usamos o METAREFA DO ALUNO de Newton.",
            "No MUNDO TAREFA DO ALUNO de IA.",
            "Percorra TAREFA DO ALUNO o range de valores.",
            "Base de TAREFA DO ALUNO ML moderno.",
            "Complete o TAREFA DO ALUNO abaixo.",
        ]
        for bad_text in bad_texts:
            with self.subTest(bad_text=bad_text):
                nb = _base_notebook(cells=[_header_cell(), _md_cell(bad_text, cell_id="m1")])
                errors = self._validate(nb)
                self.assertTrue(any("residual 'TAREFA DO ALUNO' text corruption" in e for e in errors))

        # Multiline heading followed by prose starting with "O objetivo" must NOT fire
        multiline_ok = "## TAREFA DO ALUNO\n\nO objetivo deste exercicio e calcular a media."
        nb_ok = _base_notebook(
            cells=[_header_cell(), _md_cell(multiline_ok, cell_id="m1"), _code_cell("x = 1", cell_id="c-tail", execution_count=1)]
        )
        self.assertEqual(self._validate(nb_ok), [])

    # ------------------------------------------------------------------
    # Rule 16: execution_count/outputs on markdown or raw cells
    # ------------------------------------------------------------------
    def test_rule16_code_only_keys_on_non_code_cells(self) -> None:
        nb_md = _base_notebook(
            cells=[_header_cell(), _md_cell("Texto normal.", cell_id="m1", execution_count=None, outputs=[])]
        )
        errors_md = self._validate(nb_md)
        self.assertTrue(any("markdown cell must not carry code-only keys" in e for e in errors_md))

        nb_raw = _base_notebook(
            cells=[_header_cell(), _raw_cell("Bloco raw.", cell_id="r1", outputs=[])]
        )
        errors_raw = self._validate(nb_raw)
        self.assertTrue(any("raw cell must not carry code-only keys" in e for e in errors_raw))

    # ------------------------------------------------------------------
    # Rule 17: raw Python exercise scaffolds in markdown vs valid CommonMark
    # ------------------------------------------------------------------
    def test_rule17_raw_exercise_scaffold_rejected(self) -> None:
        bad_cases = [
            "# TAREFA DO ALUNO\nmedia = None",
            "Calcule a ACF.= None # TAREFA DO ALUNO",
            "# TAREFA DO ALUNO\ndef resolver(x):\n    return x",
            # Unmatched backtick in paragraph 1 must NOT swallow raw scaffold in paragraph 2
            "Nota com crase `solta no primeiro paragrafo.\n\n# TAREFA DO ALUNO\nx = None\n\nOutra crase `aqui.",
            # CommonMark §4.5 Ex. 137: backtick fence info string containing '`' does NOT open a fence
            "```foo`bar\n# TAREFA DO ALUNO\nx = None\n```",
            # Exiting list container closes an unclosed fence; dedented lines are outside the fence
            "- item da lista\n\n  ```python\n  exemplo = 1\n\n# TAREFA DO ALUNO\nx = None",
        ]
        for text in bad_cases:
            with self.subTest(text=text[:40]):
                nb = _base_notebook(cells=[_header_cell(), _md_cell(text, cell_id="m1")])
                errors = self._validate(nb)
                self.assertTrue(
                    any("raw Python exercise scaffold outside a code fence" in e for e in errors),
                    f"Expected Rule 17 error for {text!r}, got {errors}",
                )

    def test_rule17_valid_markdown_and_fences_allowed(self) -> None:
        ok_cases = [
            "# TAREFA DO ALUNO: explique a intuicao do gradiente",
            "Na TAREFA DO ALUNO, substitua `x = None` pelo valor correto.",
            "Na TAREFA DO ALUNO, use ``x = None`` como ponto de partida.",
            "~~~python\n# TAREFA DO ALUNO\nx = None\n~~~",
            "````markdown\n```python\n# TAREFA DO ALUNO\nx = None\n```\n````",
            "- Passo 1:\n\n  ```python\n  # TAREFA DO ALUNO\n  x = None\n  ```\n\nFim da lista.",
        ]
        for text in ok_cases:
            with self.subTest(text=text[:40]):
                nb = _base_notebook(
                    cells=[_header_cell(), _md_cell(text, cell_id="m1"), _code_cell("x = 1", cell_id="c-tail", execution_count=1)]
                )
                errors = self._validate(nb)
                self.assertFalse(
                    any("raw Python exercise scaffold" in e for e in errors),
                    f"Unexpected Rule 17 error for {text!r}: {errors}",
                )

    # ------------------------------------------------------------------
    # Rule 18: absolute /tmp/ and /private/tmp/ paths
    # ------------------------------------------------------------------
    def test_rule18_absolute_tmp_paths_rejected_and_safe_paths_allowed(self) -> None:
        bad_paths = [
            "out = '/tmp/saida.csv'",
            "out = '/private/tmp/saida.csv'",
            "from pathlib import Path\np = Path('/tmp')",
            "p = '/private/tmp'",
            "Salve em /tmp/arquivo.txt para testar.",
        ]
        for snippet in bad_paths:
            with self.subTest(bad=snippet):
                nb = _base_notebook(cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)])
                errors = self._validate(nb)
                self.assertTrue(
                    any("non-portable temporary path" in e for e in errors),
                    f"Expected Rule 18 error for {snippet!r}, got {errors}",
                )

        allowed_paths = [
            "p = './tmp/saida.csv'",
            "p = '../tmp/saida.csv'",
            "url = 'https://example.com/tmp/data.json'",
            "p = '/tmp_other/file.csv'",
            "p = 'cache/tmp/data.csv'",
        ]
        for snippet in allowed_paths:
            with self.subTest(allowed=snippet):
                nb = _base_notebook(cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)])
                self.assertEqual(self._validate(nb), [])

    # ------------------------------------------------------------------
    # Rule 19: strict separation of exercise vs solution tags
    # ------------------------------------------------------------------
    def test_rule19_forbids_dual_tags_and_misplaced_tarefa_in_code(self) -> None:
        # Dual tags on code cell -> rejected
        nb_dual_code = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("x = 1\nprint(x)", cell_id="c1", execution_count=1, tags=["exercise", "solution"]),
            ]
        )
        self.assertTrue(
            any("must not carry both 'exercise' and 'solution' tags" in e for e in self._validate(nb_dual_code))
        )

        # Dual tags on markdown cell -> rejected
        nb_dual_md = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("### Exercicio 1", cell_id="m1", tags=["exercise", "solution"]),
                _code_cell("x = 1\nprint(x)", cell_id="s1", execution_count=1, tags=["solution"]),
            ]
        )
        self.assertTrue(
            any("must not carry both 'exercise' and 'solution' tags" in e for e in self._validate(nb_dual_md))
        )

        # Code cell with TAREFA DO ALUNO tagged only solution -> rejected
        nb_tarefa_sol = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("# TAREFA DO ALUNO\nx = 1\nprint(x)", cell_id="s1", execution_count=1, tags=["solution"]),
            ]
        )
        self.assertTrue(
            any("code cell with 'TAREFA DO ALUNO' must be tagged 'exercise'" in e for e in self._validate(nb_tarefa_sol))
        )

        # Code cell with TAREFA DO ALUNO and no tags -> rejected
        nb_tarefa_untagged = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("# TAREFA DO ALUNO\nx = 1", cell_id="c1", execution_count=1),
            ]
        )
        self.assertTrue(
            any(
                "code cell with 'TAREFA DO ALUNO' must be tagged 'exercise'" in e
                for e in self._validate(nb_tarefa_untagged)
            )
        )

        # Clean adjacent exercise scaffold + solution pair -> accepted
        nb_clean = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("### Exercicio 1", cell_id="m1", tags=["exercise"]),
                _code_cell("# TAREFA DO ALUNO\nx = None", cell_id="ex1", execution_count=None, tags=["exercise"]),
                _code_cell("x = 42\nprint(x)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_clean), [])

    # ------------------------------------------------------------------
    # Rule 20: 'removed' placeholder comments and constant print-only code cells
    # ------------------------------------------------------------------
    def test_rule20_removed_comment_rejected_and_string_or_exercise_allowed(self) -> None:
        bad_snippets = [
            "# Removed: scipy.integrate\nx = 1",
            "x = 1  # scipy.stats removed",
            "%matplotlib inline\n# scipy removed",
            "%matplotlib inline\nx = 1  # removed",
        ]
        for snippet in bad_snippets:
            with self.subTest(bad=snippet):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)]
                )
                errors = self._validate(nb)
                self.assertTrue(
                    any("contains 'removed' placeholder comment" in e for e in errors),
                    f"Expected Rule 20(a) error for {snippet!r}, got {errors}",
                )

        # String literal containing '# removed' must NOT fire (tokenize separates COMMENT vs STRING)
        nb_str = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell('msg = "# removed"\nprint(msg)', cell_id="c1", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_str), [])

        # Exercise cell is exempt from Rule 20
        nb_ex = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "# TAREFA DO ALUNO (removed scaffold note)\nprint('placeholder')",
                    cell_id="ex1",
                    execution_count=None,
                    tags=["exercise"],
                ),
                _code_cell("x = 1 + 1\nprint(x)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_ex), [])

    def test_rule20_constant_print_only_rejected_and_dynamic_prints_allowed(self) -> None:
        bad_snippets = [
            'print("MLE: Parameter estimation")',
            'print("Linha 1")\nprint("Linha 2", 42)',
            '"""Cabecalho"""\nprint("placeholder")',
            'print("Cabecalho", end="\\n")',
            'print("Cabecalho", flush=True)',
            '%matplotlib inline\nprint("placeholder")',
        ]
        for snippet in bad_snippets:
            with self.subTest(bad=snippet):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)]
                )
                errors = self._validate(nb)
                self.assertTrue(
                    any("code cell contains only constant print() statements" in e for e in errors),
                    f"Expected Rule 20(b) error for {snippet!r}, got {errors}",
                )

        # Legitimate dynamic prints (like 1_1 [31], 3_0 [40]), BinOp constants,
        # dynamic kwargs / **opts, docstring-only, and comment-only cells must pass.
        allowed_snippets = [
            'print(f"Linhas: {len([1, 2])}")',
            'print("Resumo:")\nprint(tips.describe())',
            'print("-" * 40)',
            'print("Cabecalho", file=buf)',
            'print("Cabecalho", **opts)',
            '"""Apenas docstring."""',
            "# Apenas um marcador curto de secao",
        ]
        for snippet in allowed_snippets:
            with self.subTest(allowed=snippet):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)]
                )
                self.assertEqual(self._validate(nb), [])

    # ------------------------------------------------------------------
    # Rule 21: commented-out plotting or statistical distribution calls
    # ------------------------------------------------------------------
    def test_rule21_commented_plot_or_stats_rejected_and_live_or_exercise_allowed(self) -> None:
        bad_snippets = [
            "x = [1, 2]\n# ax.plot(x, x)",
            "x = [1, 2]\n# ax2.plot(x, x)",
            "x = [1, 2]\n# # contour = ax.contour(X, Y, Z)",
            "x = [1, 2]\n#     ax.fill_between(x, 0, 1)",
            "x = [1, 2]\n# axes[0].plot(x, x)",
            "x = [1, 2]\n# axes[0, 1].contour(X, Y, Z)",
            "x = [1, 2]\n# axes[0][1].plot(x, x)",
            "x = [1, 2]\n# plt.fill_between(x, 0, 1)",
            "x = [1, 2]\n# pdf = stats.norm.pdf(x, 0, 1)",
            "x = [1, 2]\n# pmf = stats.binom.pmf(x, 10, 0.5)",
            "x = [1, 2]\n# print(f'P = {stats.norm.cdf(1.0, 0, 1):.4f}')",
            "%matplotlib inline\n# ax.plot(x, x)",
        ]
        for snippet in bad_snippets:
            with self.subTest(bad=snippet):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)]
                )
                errors = self._validate(nb)
                self.assertTrue(
                    any("commented-out plot or statistical calculation" in e for e in errors),
                    f"Expected Rule 21 error for {snippet!r}, got {errors}",
                )

        # Live calls, inline comments after live code, normal prose comments,
        # multiline string literals, Python cell-magic with multiline string,
        # multiline modulo continuations starting with `%`, and non-Python
        # cell-magics pass.
        allowed_snippets = [
            "# Curva teorica da normal\npdf = stats.norm.pdf(x, 0, 1)\nax.plot(x, pdf)",
            "ax.plot(x, y)  # equivalente a plt.plot(x, y)",
            'example = """\n# ax.plot(x, y)\n# pdf = stats.norm.pdf(x, 0, 1)\n"""\nprint(example)',
            'msg = """\n!nota importante\n%percentual\n"""\nprint(msg)',
            "resto = (10\n         % 3)\nprint(resto)",
            "x = 10 \\\n% 3\nprint(x)",
            "%%time\nresto = (10\n         % 3)\nprint(resto)",
            "resto = (10\n         % 3)\n%matplotlib inline\nprint(resto)",
            "y = 3\nx = 10 \\\n% y\n%matplotlib inline\nprint(x)",
            "%%time\nresto = (10\n         % 3)\n%matplotlib inline\nprint(resto)",
            's = "abc\\\n["\n%matplotlib inline\nresto = (10\n         % 3)\nprint(s, resto)',
            '%%capture\ns = """\n# ax.plot(x, y)\n"""\nprint(s)',
            "%%bash\n# ax.plot(x, y)\n# removed\necho ok",
        ]
        for snippet in allowed_snippets:
            with self.subTest(allowed=snippet[:40]):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)]
                )
                self.assertEqual(self._validate(nb), [])

        # Exercise cells are exempt from Rule 21
        nb_ex = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "# TAREFA DO ALUNO\n# ax.plot(x, y)\nresultado = None",
                    cell_id="ex1",
                    execution_count=None,
                    tags=["exercise"],
                ),
                _code_cell("resultado = 1\nprint(resultado)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_ex), [])

    # ------------------------------------------------------------------
    # Rule 22: empty, identity, or parameter-ignoring forward() methods
    # ------------------------------------------------------------------
    def test_rule22_invalid_forward_rejected_and_real_or_exercise_allowed(self) -> None:
        bad_forwards = [
            # 5D_4 [8] pattern: ignores x_seq completely
            (
                "class Seq2SeqSimple:\n"
                "    def forward(self, x_seq):\n"
                "        h = np.zeros((self.hidden_size, 1))\n"
                "        return np.tanh(h)",
                "does not reference input parameters",
            ),
            # 5D_4 [10, 12, 14] pattern: identity return x
            (
                "class TCNLayer:\n"
                "    def forward(self, x):\n"
                "        return x",
                "identity forward()",
            ),
            # Preceded by line-magic %matplotlib inline (top-level or mid-cell or indented)
            (
                "%matplotlib inline\n"
                "class MagicLayer:\n"
                "    def forward(self, x):\n"
                "        return x",
                "identity forward()",
            ),
            (
                "# config\n"
                "%matplotlib inline\n"
                "class MidCellMagicLayer:\n"
                "    def forward(self, x):\n"
                "        return x",
                "identity forward()",
            ),
            (
                "if profiling:\n"
                "    %timeit x\n"
                "class IndentedMagicLayer:\n"
                "    def forward(self, x):\n"
                "        return x",
                "identity forward()",
            ),
            (
                "%%time\n"
                "class CellMagicLayer:\n"
                "    def forward(self, x):\n"
                "        return x",
                "identity forward()",
            ),
            (
                '%%time\n'
                's = "abc\\\n'
                '["\n'
                "%matplotlib inline\n"
                "class ContinuedStringMagicLayer:\n"
                "    def forward(self, x):\n"
                "        return x",
                "identity forward()",
            ),
            # Identity with leading docstring
            (
                "class IdentityWithDoc:\n"
                "    def forward(self, x):\n"
                '        """Passa direto."""\n'
                "        return x",
                "identity forward()",
            ),
            # Empty/pass or ellipsis body
            (
                "class EmptyPass:\n"
                "    def forward(self, x):\n"
                '        """Placeholder."""\n'
                "        pass",
                "empty/pass forward()",
            ),
            (
                "class EmptyEllipsis:\n"
                "    def forward(self, x):\n"
                "        ...",
                "empty/pass forward()",
            ),
            # Async forward returning identity
            (
                "class AsyncLayer:\n"
                "    async def forward(self, x):\n"
                "        return x",
                "identity forward()",
            ),
            # Overwrite before reading input parameter
            (
                "class OverwriteLayer:\n"
                "    def forward(self, x):\n"
                "        x = np.zeros(1)\n"
                "        return np.tanh(x)",
                "does not reference input parameters",
            ),
            # Overwrite in both if/else branches before reading
            (
                "class BranchOverwriteLayer:\n"
                "    def forward(self, x):\n"
                "        if self.flag:\n"
                "            x = np.zeros(1)\n"
                "        else:\n"
                "            x = np.ones(1)\n"
                "        return np.tanh(x)",
                "does not reference input parameters",
            ),
            # Comprehension shadowing parameter name
            (
                "class CompShadowLayer:\n"
                "    def forward(self, x):\n"
                "        return [x for x in range(3)]",
                "does not reference input parameters",
            ),
            # Nested function shadowing via parameter
            (
                "class NestedParamShadowLayer:\n"
                "    def forward(self, x):\n"
                "        def h(x):\n"
                "            return x\n"
                "        return h(1)",
                "does not reference input parameters",
            ),
            # Nested function shadowing via local assignment
            (
                "class NestedLocalShadowLayer:\n"
                "    def forward(self, x):\n"
                "        def h():\n"
                "            x = 1\n"
                "            return x\n"
                "        return h()",
                "does not reference input parameters",
            ),
            # Lambda shadowing parameter name
            (
                "class LambdaShadowLayer:\n"
                "    def forward(self, x):\n"
                "        f = lambda x: x\n"
                "        return f(1)",
                "does not reference input parameters",
            ),
            # Terminated if-branch (return) must not keep x live after else overwrites it
            (
                "class TerminatedIfLayer:\n"
                "    def forward(self, x):\n"
                "        if self.disabled:\n"
                "            return np.zeros(1)\n"
                "        else:\n"
                "            x = np.ones(1)\n"
                "        return np.tanh(x)",
                "does not reference input parameters",
            ),
            # try/except/else where both except and else overwrite x
            (
                "class TryExceptElseOverwriteLayer:\n"
                "    def forward(self, x):\n"
                "        try:\n"
                "            y = 1\n"
                "        except Exception:\n"
                "            x = np.zeros(1)\n"
                "        else:\n"
                "            x = np.ones(1)\n"
                "        return np.tanh(x)",
                "does not reference input parameters",
            ),
            # Exhaustive match with irrefutable case _ overwriting x in all cases
            (
                "class MatchOverwriteLayer:\n"
                "    def forward(self, x):\n"
                "        match self.mode:\n"
                '            case "a":\n'
                "                x = np.zeros(1)\n"
                "            case _:\n"
                "                x = np.ones(1)\n"
                "        return np.tanh(x)",
                "does not reference input parameters",
            ),
            # Late-binding closure called AFTER x is overwritten
            (
                "class LateBindingDefLayer:\n"
                "    def forward(self, x):\n"
                "        def h():\n"
                "            return np.tanh(x)\n"
                "        x = np.zeros(1)\n"
                "        return h()",
                "does not reference input parameters",
            ),
            # Late-binding lambda called AFTER x is overwritten
            (
                "class LateBindingLambdaLayer:\n"
                "    def forward(self, x):\n"
                "        f = lambda: np.tanh(x)\n"
                "        x = np.zeros(1)\n"
                "        return f()",
                "does not reference input parameters",
            ),
            # Nested function writing x via nonlocal before x is read
            (
                "class NonlocalOverwriteLayer:\n"
                "    def forward(self, x):\n"
                "        def h():\n"
                "            nonlocal x\n"
                "            x = np.zeros(1)\n"
                "        h()\n"
                "        return np.tanh(x)",
                "does not reference input parameters",
            ),
            # Nested function declaring global x shadows enclosing forward param
            (
                "class GlobalShadowLayer:\n"
                "    def forward(self, x):\n"
                "        def h():\n"
                "            global x\n"
                "            return np.tanh(x)\n"
                "        return h()",
                "does not reference input parameters",
            ),
        ]
        for snippet, expected_fragment in bad_forwards:
            with self.subTest(expected=expected_fragment, snippet=snippet[:45]):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)]
                )
                errors = self._validate(nb)
                self.assertTrue(
                    any("invalid forward() method" in e and expected_fragment in e for e in errors),
                    f"Expected Rule 22 ({expected_fragment}) for {snippet!r}, got {errors}",
                )

        # Valid forward methods (uses parameter, rebinds after reading, closure,
        # comprehension over x, partial branch overwrite, kwonly, no extra params)
        allowed_forwards = [
            (
                "class LinearLayer:\n"
                "    def forward(self, x):\n"
                "        return x @ self.W + self.b"
            ),
            (
                "class RebindAfterReadLayer:\n"
                "    def forward(self, x):\n"
                "        x = x + 1\n"
                "        return x"
            ),
            (
                "class AugAssignLayer:\n"
                "    def forward(self, x):\n"
                "        x += 1\n"
                "        return x"
            ),
            (
                "class ClosureLayer:\n"
                "    def forward(self, x):\n"
                "        def h():\n"
                "            return self.net(x)\n"
                "        return h()"
            ),
            (
                "class EscapingLambdaLayer:\n"
                "    def forward(self, x):\n"
                "        return lambda: self.net(x)"
            ),
            (
                "class NamedEscapingLambdaLayer:\n"
                "    def forward(self, x):\n"
                "        f = lambda: self.net(x)\n"
                "        return f"
            ),
            (
                "class DefaultEarlyBindLayer:\n"
                "    def forward(self, x):\n"
                "        def h(v=x):\n"
                "            return np.tanh(v)\n"
                "        x = np.zeros(1)\n"
                "        return h()"
            ),
            (
                "class NonlocalReadWriteLayer:\n"
                "    def forward(self, x):\n"
                "        def h():\n"
                "            nonlocal x\n"
                "            x = x + 1\n"
                "        h()\n"
                "        return np.tanh(x)"
            ),
            (
                "class NonExhaustiveMatchLayer:\n"
                "    def forward(self, x):\n"
                "        match self.mode:\n"
                '            case "a":\n'
                "                x = np.zeros(1)\n"
                "        return np.tanh(x)"
            ),
            (
                "class CompReadLayer:\n"
                "    def forward(self, x):\n"
                "        return [v * 2 for v in x]"
            ),
            (
                "class BranchReadLayer:\n"
                "    def forward(self, x):\n"
                "        if self.reset:\n"
                "            x = np.zeros(1)\n"
                "        else:\n"
                "            return self.net(x)\n"
                "        return np.tanh(x)"
            ),
            (
                "class MaskedLayer:\n"
                "    def forward(self, x, *, mask=None):\n"
                "        return x * mask if mask is not None else x + 1"
            ),
            (
                "class ConstantBias:\n"
                "    def forward(self):\n"
                "        return self.bias"
            ),
            (
                "def forward(x):\n"
                "    return x"
            ),
        ]
        for snippet in allowed_forwards:
            with self.subTest(allowed=snippet[:45]):
                nb = _base_notebook(
                    cells=[_header_cell(), _code_cell(snippet, cell_id="c1", execution_count=1)]
                )
                self.assertEqual(self._validate(nb), [])

        # Exercise cells are exempt from Rule 22
        nb_ex = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    "# TAREFA DO ALUNO\nclass StubLayer:\n    def forward(self, x):\n        pass",
                    cell_id="ex1",
                    execution_count=None,
                    tags=["exercise"],
                ),
                _code_cell(
                    "class RealLayer:\n    def forward(self, x):\n        return x * 2",
                    cell_id="sol1",
                    execution_count=2,
                    tags=["solution"],
                ),
            ]
        )
        self.assertEqual(self._validate(nb_ex), [])

    # ------------------------------------------------------------------
    # Rule 23: 'solution' tag forbidden on non-code cells (markdown and raw)
    # ------------------------------------------------------------------
    def test_rule23_forbids_solution_tag_on_non_code_and_allows_on_code(self) -> None:
        nb_bad = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("### Solucao comentada", cell_id="m1", tags=["solution"]),
            ]
        )
        errors = self._validate(nb_bad)
        self.assertTrue(
            any("markdown cell must not carry 'solution' tag" in e for e in errors),
            f"Expected Rule 23 error, got {errors}",
        )

        nb_bad_raw = _base_notebook(
            cells=[
                _header_cell(),
                _raw_cell("solucao em raw", cell_id="r1", metadata={"tags": ["solution"]}),
                _code_cell("x = 1", cell_id="c-tail", execution_count=1),
            ]
        )
        errors_raw = self._validate(nb_bad_raw)
        self.assertTrue(
            any("raw cell must not carry 'solution' tag" in e for e in errors_raw),
            f"Expected Rule 23 error for raw cell, got {errors_raw}",
        )

        # Code cell with 'solution' tag is valid (and markdown without 'solution' is valid)
        nb_ok = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("### Exercicio 1", cell_id="m1", tags=["exercise"]),
                _code_cell("# TAREFA DO ALUNO\nx = None", cell_id="ex1", execution_count=None, tags=["exercise"]),
                _md_cell("Explicacao da solucao em markdown sem tag solution.", cell_id="m2"),
                _code_cell("x = 10\nprint(x)", cell_id="sol1", execution_count=2, tags=["solution"]),
            ]
        )
        self.assertEqual(self._validate(nb_ok), [])

    # ------------------------------------------------------------------
    # Additional structural, security & tag hygiene guards (Astra/Neon)
    # ------------------------------------------------------------------
    def test_truncated_notebook_without_body_or_code_cells_rejected(self) -> None:
        nb_header_only = _base_notebook(cells=[_header_cell()])
        errors_header = self._validate(nb_header_only)
        self.assertTrue(any("only a header cell and no body" in e for e in errors_header), errors_header)
        self.assertTrue(any("notebook has no code cells" in e for e in errors_header), errors_header)

        nb_md_only = _base_notebook(cells=[_header_cell(), _md_cell("Apenas texto.", cell_id="m1")])
        errors_md = self._validate(nb_md_only)
        self.assertTrue(any("notebook has no code cells" in e for e in errors_md), errors_md)

    def test_invalid_cell_type_and_forbidden_skip_execution_tag(self) -> None:
        for bad_type in ("bogus", [], {}):
            with self.subTest(bad_type=bad_type):
                nb_bad_type = _base_notebook(
                    cells=[
                        _header_cell(),
                        {"cell_type": bad_type, "id": "b1", "metadata": {}, "source": "abc"},
                        _code_cell("x = 1", cell_id="c1", execution_count=1),
                    ]
                )
                errors_type = self._validate(nb_bad_type)
                self.assertTrue(any("invalid cell_type" in e for e in errors_type), errors_type)

        for bad_tag in ("skip-execution", vn.DISABLED_SKIP_TAG, "", "   ", 123):
            for cell in (
                _code_cell("x = 1", cell_id="c1", execution_count=1, tags=[bad_tag]),  # type: ignore[list-item]
                _md_cell("Texto", cell_id="m1", tags=[bad_tag]),  # type: ignore[list-item]
            ):
                with self.subTest(cell_type=cell["cell_type"], bad_tag=bad_tag):
                    nb_tag = _base_notebook(
                        cells=[
                            _header_cell(),
                            cell,
                            _code_cell("y = 2", cell_id="c2", execution_count=1 if cell["cell_type"] != "code" else 2),
                        ]
                    )
                    errors_tag = self._validate(nb_tag)
                    expected_msg = (
                        f"forbidden tag {bad_tag!r}"
                        if bad_tag in ("skip-execution", vn.DISABLED_SKIP_TAG)
                        else "invalid empty or non-string tag"
                    )
                    self.assertTrue(any(expected_msg in e for e in errors_tag), errors_tag)

        for bad_tags_val in ("exercise", None):
            nb_nonlist_tags = _base_notebook(
                cells=[
                    _header_cell(),
                    {"cell_type": "code", "id": "c1", "metadata": {"tags": bad_tags_val}, "execution_count": 1, "outputs": [], "source": "x = 1"},
                ]
            )
            self.assertTrue(any("metadata.tags must be a list" in e for e in self._validate(nb_nonlist_tags)))

    def test_malformed_json_shapes_and_non_int_execution_count_handled_gracefully(self) -> None:
        for payload, expected in (
            ("[]", "notebook root must be a JSON object"),
            ('{"cells": "bad"}', "notebook 'cells' must be a list"),
            ('{"cells": null}', "notebook 'cells' must be a list"),
        ):
            with self.subTest(payload=payload):
                errors = self._validate(payload)
                self.assertTrue(any(expected in e for e in errors), errors)

        nb_bad_source = _base_notebook(
            cells=[
                _header_cell(),
                {"cell_type": "code", "id": "c1", "metadata": {}, "execution_count": 1, "outputs": [], "source": [None]},
            ]
        )
        errors_src = self._validate(nb_bad_source)
        self.assertTrue(any("invalid cell 'source'" in e for e in errors_src), errors_src)

        nb_bad_ec = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("x = 1", cell_id="c1", execution_count="1"),  # type: ignore[arg-type]
                _code_cell("y = 2", cell_id="c2", execution_count=True),  # type: ignore[arg-type]
            ]
        )
        errors_ec = self._validate(nb_bad_ec)
        self.assertTrue(any("invalid execution_count '1'" in e for e in errors_ec), errors_ec)
        self.assertTrue(any("invalid execution_count True" in e for e in errors_ec), errors_ec)

        for bad_cell in ("not-a-dict", None):
            nb_bad_cell = _base_notebook(
                cells=[
                    _header_cell(),
                    bad_cell,  # type: ignore[list-item]
                    _code_cell("x = 1", cell_id="c1", execution_count=1),
                ]
            )
            errors_cell = self._validate(nb_bad_cell)
            self.assertTrue(any("cell must be a JSON object" in e for e in errors_cell), errors_cell)

        # Isolated Unicode surrogate in source (including inside glued-comment snippet)
        # must return clean structural error and print cleanly under strict UTF-8 stdout
        import contextlib
        import io as _io

        nb_surrogate = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell('x = 1 # abc# Faz\ud800\nprint(x)', cell_id="c1", execution_count=1),
            ]
        )
        surrogate_json = json.dumps(nb_surrogate, ensure_ascii=True)
        errors_surr = self._validate(surrogate_json)
        self.assertTrue(any("invalid Unicode surrogate character" in e for e in errors_surr), errors_surr)
        self.assertTrue(any("comment glued after word" in e for e in errors_surr), errors_surr)

        fake_root = self.tmpdir / "repo_surr"
        nb_dir = fake_root / "notebooks" / "00-matematica"
        nb_dir.mkdir(parents=True)
        (nb_dir / "0_1_surr.ipynb").write_text(surrogate_json, encoding="utf-8")
        (fake_root / "README.md").write_text("# OK\n", encoding="utf-8")
        _write_min_catalog(fake_root, ["notebooks/00-matematica/0_1_surr.ipynb"])
        buf = _io.BytesIO()
        strict_stdout = _io.TextIOWrapper(buf, encoding="utf-8", errors="strict")
        with mock.patch.object(vn, "ROOT", fake_root), mock.patch.object(
            vn, "NOTEBOOK_ROOT", fake_root / "notebooks"
        ), contextlib.redirect_stdout(strict_stdout):
            rc = vn.main()
        strict_stdout.flush()
        self.assertEqual(rc, 1)
        printed = buf.getvalue().decode("utf-8", errors="strict")
        self.assertIn("comment glued after word", printed)

        # String nbformat_minor ("5") or superscript ("²") must flag invalid version without crashing
        nb_str_minor = _base_notebook(
            cells=[
                _header_cell(cell_id="dup"),
                _code_cell("x = 1", cell_id="dup", execution_count=1),
            ],
            nbformat_minor="5",  # type: ignore[arg-type]
        )
        errors_minor = self._validate(nb_str_minor)
        self.assertTrue(any("invalid nbformat version" in e for e in errors_minor), errors_minor)
        self.assertTrue(any("duplicate cell id 'dup'" in e for e in errors_minor), errors_minor)

        nb_sup_minor = _base_notebook(nbformat_minor="²")  # type: ignore[arg-type]
        errors_sup = self._validate(nb_sup_minor)
        self.assertTrue(any("invalid nbformat version" in e for e in errors_sup), errors_sup)

    def test_sensitive_paths_in_outputs_metadata_and_user_home_rejected(self) -> None:
        # Leak in stream output (/tmp/) including split fragments across list items
        for text_payload in (["/tmp/leak/file.csv\n"], ["/tm", "p/file.csv\n"]):
            with self.subTest(text_payload=text_payload):
                nb_tmp_out = _base_notebook(
                    cells=[
                        _header_cell(),
                        _code_cell(
                            "print('ok')",
                            cell_id="c1",
                            execution_count=1,
                            outputs=[{"output_type": "stream", "name": "stdout", "text": text_payload}],
                        ),
                    ]
                )
                self.assertTrue(any("non-portable temporary path" in e for e in self._validate(nb_tmp_out)))

        # Leak inside textual image/svg+xml output
        for svg_payload in (
            "<svg><text>/Users/alice/secret.csv</text></svg>",
            ["<svg>", "<text>/Users/alice", "/secret.csv</text></svg>"],
        ):
            with self.subTest(svg_payload=svg_payload):
                nb_svg = _base_notebook(
                    cells=[
                        _header_cell(),
                        _code_cell(
                            "display_svg()",
                            cell_id="c1",
                            execution_count=1,
                            outputs=[{"output_type": "display_data", "data": {"image/svg+xml": svg_payload}}],
                        ),
                    ]
                )
                self.assertTrue(any("non-portable user home path" in e for e in self._validate(nb_svg)))

        # Leak in cell metadata (both values and dict keys) and notebook metadata (/Users/, /home/, Unicode NFC/NFD)
        nb_user_meta = _base_notebook(
            cells=[
                _header_cell(),
                {
                    **_code_cell("print('ok')", cell_id="c1", execution_count=1),
                    "metadata": {
                        "custom_path": "/Users/alice/dev/secret.csv",
                        "/home/joão/proj/key.csv": True,
                        "/home/joa\u0303o/nfd/key.csv": True,
                    },
                },
            ]
        )
        nb_user_meta["metadata"]["author_home"] = "/home/bob/work"
        errors_meta = self._validate(nb_user_meta)
        self.assertTrue(any("cell 2 metadata" in e and "/Users/alice/" in e for e in errors_meta), errors_meta)
        self.assertTrue(any("cell 2 metadata" in e and "/home/joão/" in e for e in errors_meta), errors_meta)
        self.assertTrue(any("notebook metadata" in e and "/home/bob/" in e for e in errors_meta), errors_meta)

        # Unicode NFC & NFD /home/ path in stream stdout output
        for user_seg in ("joão", "joa\u0303o"):
            with self.subTest(user_seg=repr(user_seg)):
                nb_unicode_out = _base_notebook(
                    cells=[
                        _header_cell(),
                        _code_cell(
                            "print('ok')",
                            cell_id="c1",
                            execution_count=1,
                            outputs=[{"output_type": "stream", "name": "stdout", "text": [f"/home/{user_seg}/proj/file.csv\n"]}],
                        ),
                    ]
                )
                self.assertTrue(
                    any("/home/joão/" in e for e in self._validate(nb_unicode_out)),
                )

        # Leak of /Users/ in code/markdown source
        nb_user_src = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("mlflow.set_tracking_uri('file:///Users/gui/mlruns')", cell_id="c1", execution_count=1),
            ]
        )
        self.assertTrue(any("non-portable user home path" in e for e in self._validate(nb_user_src)))

        # URLs containing /home/ or /tmp/ and binary image payloads must NOT false-fire
        nb_safe = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell(
                    'url = "https://example.com/home/docs"',
                    cell_id="c1",
                    execution_count=1,
                    outputs=[{"output_type": "display_data", "data": {"image/png": "/Users/base64blob"}}],
                ),
            ]
        )
        self.assertEqual(self._validate(nb_safe), [])

    # ------------------------------------------------------------------
    # Repository-level validation
    # ------------------------------------------------------------------
    def test_validate_repository_passes_on_real_repo(self) -> None:
        errors = vn.validate_repository()
        self.assertEqual(errors, [])

    def test_validate_repository_rejects_extra_root_md_txt_and_ipynb(self) -> None:
        fake_root = self.tmpdir / "repo"
        nb_dir = fake_root / "notebooks" / "00-matematica"
        nb_dir.mkdir(parents=True)
        (nb_dir / "0_1_ok.ipynb").write_text(json.dumps(_base_notebook()), encoding="utf-8")
        (fake_root / "README.md").write_text("# OK\n", encoding="utf-8")
        (fake_root / "NOTES.md").write_text("# Extra doc\n", encoding="utf-8")
        (fake_root / "scratch.txt").write_text("extra\n", encoding="utf-8")
        (fake_root / "loose.ipynb").write_text(json.dumps(_base_notebook()), encoding="utf-8")
        _write_min_catalog(fake_root, ["notebooks/00-matematica/0_1_ok.ipynb"])

        with mock.patch.object(vn, "ROOT", fake_root), mock.patch.object(vn, "NOTEBOOK_ROOT", fake_root / "notebooks"):
            errors = vn.validate_repository()

        self.assertTrue(any("NOTES.md" in e and "README.md" in e for e in errors))
        self.assertTrue(any("scratch.txt" in e and "README.md" in e for e in errors))
        self.assertTrue(any("repository root contains notebooks" in e and "loose.ipynb" in e for e in errors))

    def test_validate_repository_allows_tests_directory(self) -> None:
        fake_root = self.tmpdir / "repo_ok"
        nb_dir = fake_root / "notebooks" / "00-matematica"
        nb_dir.mkdir(parents=True)
        (fake_root / "tests").mkdir()
        (fake_root / "README.md").write_text("# OK\n", encoding="utf-8")
        (nb_dir / "0_1_ok.ipynb").write_text(json.dumps(_base_notebook()), encoding="utf-8")
        _write_min_catalog(fake_root, ["notebooks/00-matematica/0_1_ok.ipynb"])

        with mock.patch.object(vn, "ROOT", fake_root), mock.patch.object(vn, "NOTEBOOK_ROOT", fake_root / "notebooks"):
            self.assertEqual(vn.validate_repository(), [])

    def test_validate_repository_requires_catalog(self) -> None:
        fake_root = self.tmpdir / "repo_sem_catalogo"
        nb_dir = fake_root / "notebooks" / "00-matematica"
        nb_dir.mkdir(parents=True)
        (nb_dir / "0_1_ok.ipynb").write_text(json.dumps(_base_notebook()), encoding="utf-8")

        with mock.patch.object(vn, "ROOT", fake_root), mock.patch.object(vn, "NOTEBOOK_ROOT", fake_root / "notebooks"):
            errors = vn.validate_repository()
        self.assertTrue(any("catalog not found" in e for e in errors), errors)

    def test_validate_repository_handles_malformed_notebooks_without_crashing(self) -> None:
        fake_root = self.tmpdir / "repo_malformed"
        nb_dir = fake_root / "notebooks" / "00-matematica"
        nb_dir.mkdir(parents=True)
        (fake_root / "README.md").write_text("# OK\n", encoding="utf-8")
        files = {
            "notebooks/00-matematica/0_1_list.ipynb": "[]",
            "notebooks/00-matematica/0_2_null_cells.ipynb": '{"cells": null}',
            "notebooks/00-matematica/0_3_null_item.ipynb": '{"cells": [null]}',
        }
        for rel, content in files.items():
            (fake_root / rel).write_text(content, encoding="utf-8")
        _write_min_catalog(fake_root, list(files))

        with mock.patch.object(vn, "ROOT", fake_root), mock.patch.object(vn, "NOTEBOOK_ROOT", fake_root / "notebooks"):
            errors = vn.validate_repository()
        self.assertTrue(any("0_1_list.ipynb: notebook root must be a JSON object" in e for e in errors), errors)
        self.assertTrue(any("0_2_null_cells.ipynb: notebook 'cells' must be a list" in e for e in errors), errors)
        self.assertTrue(any("0_3_null_item.ipynb: cell 1: cell must be a JSON object" in e for e in errors), errors)

    def test_validate_repository_relative_paths_and_readme_link_checks(self) -> None:
        fake_root = self.tmpdir / "repo_links"
        dir_00 = fake_root / "notebooks" / "00-matematica"
        dir_01 = fake_root / "notebooks" / "01-estatistica"
        dir_00.mkdir(parents=True)
        dir_01.mkdir(parents=True)

        # 0_1 uses wrong repo-relative path 'notebooks/01-estatistica/1_1_ok.ipynb'
        # instead of '../01-estatistica/1_1_ok.ipynb'
        nb_00 = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("Link errado: [alvo](notebooks/01-estatistica/1_1_ok.ipynb)", cell_id="m1"),
                _code_cell("x = 1", cell_id="c1", execution_count=1),
            ]
        )
        nb_01 = _base_notebook(
            cells=[
                _header_cell(),
                _md_cell("Link correto: [volta](../00-matematica/0_1_ok.ipynb)", cell_id="m1"),
                _code_cell("y = 2", cell_id="c1", execution_count=1),
            ]
        )
        (dir_00 / "0_1_ok.ipynb").write_text(json.dumps(nb_00), encoding="utf-8")
        (dir_01 / "1_1_ok.ipynb").write_text(json.dumps(nb_01), encoding="utf-8")
        (fake_root / "README.md").write_text(
            '# Repo\n\nVeja [doc](docs/inexistente.md "Referência").\n',
            encoding="utf-8",
        )
        catalog = {
            "versao": 1,
            "modulos": [
                {"id": "00", "titulo": "Matemática", "pasta": "notebooks/00-matematica"},
                {"id": "01", "titulo": "Estatística", "pasta": "notebooks/01-estatistica"},
            ],
            "notebooks": [
                {
                    "arquivo": "notebooks/00-matematica/0_1_ok.ipynb",
                    "modulo": "00",
                    "tempo_estimado_horas": [2, 4],
                    "tempo_origem": "estimativa",
                    "pre_requisitos": [],
                    "pre_requisitos_origem": "sequencia",
                },
                {
                    "arquivo": "notebooks/01-estatistica/1_1_ok.ipynb",
                    "modulo": "01",
                    "tempo_estimado_horas": [2, 4],
                    "tempo_origem": "estimativa",
                    "pre_requisitos": ["0_1_ok"],
                    "pre_requisitos_origem": "sequencia",
                },
            ],
        }
        (fake_root / "notebooks" / vn.CATALOG_NAME).write_text(json.dumps(catalog), encoding="utf-8")

        with mock.patch.object(vn, "ROOT", fake_root), mock.patch.object(vn, "NOTEBOOK_ROOT", fake_root / "notebooks"):
            errors = vn.validate_repository()

        self.assertTrue(
            any("0_1_ok.ipynb:" in e and "references missing notebook notebooks/01-estatistica/1_1_ok.ipynb" in e for e in errors),
            errors,
        )
        self.assertFalse(
            any("1_1_ok.ipynb:" in e and "references missing notebook" in e for e in errors),
            errors,
        )
        self.assertTrue(
            any("README.md: broken local link 'docs/inexistente.md'" in e for e in errors),
            errors,
        )


def _nb_with_header(extra_header: str = "") -> dict:
    header = _md_cell(f"{vn.HEADER_MARKER}\n# Aula Exemplo\n\nResumo do conteudo.", cell_id="header-0")
    cells = [header]
    if extra_header:
        cells.append(_md_cell(extra_header, cell_id="md-tempo"))
    cells.append(_code_cell("x = 1 + 1\nprint(x)", cell_id="code-1", execution_count=1))
    return _base_notebook(cells)


class ValidateCatalogTestCase(unittest.TestCase):
    """notebooks/catalogo.json: cada regra tem a sua mensagem e o seu teste."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self._tmpdir.name) / "repo"
        for folder in ("00-matematica", "01-estatistica", "05-dominios-aplicados/05A-cv", "06-mlops"):
            (self.root / "notebooks" / folder).mkdir(parents=True)
        self.files = {
            "notebooks/00-matematica/0_1_a.ipynb": _nb_with_header("**Tempo estimado:** 3\u20134 horas"),
            "notebooks/00-matematica/0_2_b.ipynb": _nb_with_header(),
            "notebooks/01-estatistica/1_1_c.ipynb": _nb_with_header("**Pré-requisitos**: 0.2 | **Tempo estimado**: 10-12h"),
            "notebooks/05-dominios-aplicados/05A-cv/5A_1_d.ipynb": _nb_with_header(),
            "notebooks/06-mlops/6_1_e.ipynb": _nb_with_header(),
        }
        for rel, nb in self.files.items():
            (self.root / rel).write_text(json.dumps(nb, ensure_ascii=False), encoding="utf-8")
        self.catalog = {
            "versao": 1,
            "modulos": [
                {"id": "00", "titulo": "Matemática", "pasta": "notebooks/00-matematica"},
                {"id": "01", "titulo": "Estatística", "pasta": "notebooks/01-estatistica"},
                {"id": "05", "titulo": "Domínios", "pasta": "notebooks/05-dominios-aplicados"},
                {"id": "05A", "titulo": "Visão", "pasta": "notebooks/05-dominios-aplicados/05A-cv", "modulo_pai": "05"},
                {"id": "06", "titulo": "MLOps", "pasta": "notebooks/06-mlops"},
            ],
            "notebooks": [
                {"arquivo": "notebooks/00-matematica/0_1_a.ipynb", "modulo": "00", "tempo_estimado_horas": [3, 4],
                 "tempo_origem": "notebook", "pre_requisitos": [], "pre_requisitos_origem": "notebook"},
                {"arquivo": "notebooks/00-matematica/0_2_b.ipynb", "modulo": "00", "tempo_estimado_horas": [8, 10],
                 "tempo_origem": "estimativa", "pre_requisitos": ["0_1_a"], "pre_requisitos_origem": "sequencia"},
                {"arquivo": "notebooks/01-estatistica/1_1_c.ipynb", "modulo": "01", "tempo_estimado_horas": [10, 12],
                 "tempo_origem": "notebook", "pre_requisitos": ["0_2_b"], "pre_requisitos_origem": "notebook"},
                {"arquivo": "notebooks/05-dominios-aplicados/05A-cv/5A_1_d.ipynb", "modulo": "05A",
                 "tempo_estimado_horas": [6, 8], "tempo_origem": "estimativa", "pre_requisitos": ["00", "1_1_c"],
                 "pre_requisitos_origem": "trilha"},
                # "05" não tem notebook na própria pasta: conta pelos submódulos (modulo_pai).
                {"arquivo": "notebooks/06-mlops/6_1_e.ipynb", "modulo": "06", "tempo_estimado_horas": [4, 6],
                 "tempo_origem": "estimativa", "pre_requisitos": ["05", "05A"], "pre_requisitos_origem": "trilha"},
            ],
        }

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _errors(self) -> list[str]:
        (self.root / "notebooks" / vn.CATALOG_NAME).write_text(json.dumps(self.catalog, ensure_ascii=False), encoding="utf-8")
        with mock.patch.object(vn, "ROOT", self.root), mock.patch.object(vn, "NOTEBOOK_ROOT", self.root / "notebooks"):
            return vn.validate_catalog(vn.iter_notebooks())

    def _assert_error(self, fragment: str) -> None:
        errors = self._errors()
        self.assertTrue(any(fragment in e for e in errors), f"{fragment!r} not in {errors}")

    def _nb(self, index: int) -> dict:
        return self.catalog["notebooks"][index]

    def test_valid_catalog_passes(self) -> None:
        self.assertEqual(self._errors(), [])

    def test_real_catalog_lists_every_notebook_once(self) -> None:
        catalog = json.loads((REPO_ROOT / "notebooks" / vn.CATALOG_NAME).read_text(encoding="utf-8"))
        listed = [n["arquivo"] for n in catalog["notebooks"]]
        real = sorted(p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / "notebooks").rglob("*.ipynb"))
        self.assertEqual(sorted(listed), real)
        self.assertEqual(len(listed), len(set(listed)))

    def test_missing_catalog(self) -> None:
        with mock.patch.object(vn, "ROOT", self.root), mock.patch.object(vn, "NOTEBOOK_ROOT", self.root / "notebooks"):
            errors = vn.validate_catalog(vn.iter_notebooks())
        self.assertTrue(any("catalog not found" in e for e in errors), errors)

    def test_top_level_keys_and_version(self) -> None:
        self.catalog["extra"] = 1
        self._assert_error("top-level keys must be exactly")
        del self.catalog["extra"]
        self.catalog["versao"] = 2
        self._assert_error("versao must be 1")
        self.catalog["versao"] = True
        self._assert_error("versao must be 1")

    def test_module_rules(self) -> None:
        self.catalog["modulos"].append({"id": "00", "titulo": "Dup", "pasta": "notebooks/00-matematica"})
        self._assert_error("duplicate module id 00")
        self.catalog["modulos"][-1] = {"id": "7x", "titulo": "X", "pasta": "notebooks/00-matematica"}
        self._assert_error("invalid module id")
        self.catalog["modulos"][-1] = {"id": "07", "titulo": "X", "pasta": "notebooks/06-nao-existe"}
        self._assert_error("is not a directory under notebooks/")
        self.catalog["modulos"][-1] = {"id": "07", "titulo": " ", "pasta": "notebooks/00-matematica"}
        self._assert_error("titulo must be a non-empty string")
        self.catalog["modulos"][-1] = {"id": "07", "titulo": "X", "pasta": "notebooks/00-matematica", "cor": "azul"}
        self._assert_error("keys must be")
        self.catalog["modulos"][-1] = {"id": "07", "titulo": "X", "pasta": "notebooks/00-matematica", "modulo_pai": "09"}
        self._assert_error("modulo_pai '09' must be a module listed before it")

    def test_notebook_missing_extra_and_duplicate(self) -> None:
        removed = self.catalog["notebooks"].pop(1)
        self.catalog["notebooks"][1]["pre_requisitos"] = []
        self._assert_error("notebook notebooks/00-matematica/0_2_b.ipynb is missing from the catalog")
        self.catalog["notebooks"].insert(1, removed)
        self.catalog["notebooks"].append(dict(removed))
        self._assert_error("listed twice")
        self.catalog["notebooks"][-1] = dict(removed, arquivo="notebooks/00-matematica/fantasma.ipynb")
        self._assert_error("is not a notebook of the repository")

    def test_notebook_keys(self) -> None:
        self._nb(0)["titulo"] = "duplicado do cabeçalho"
        self._assert_error("keys must be exactly")

    def test_module_assignment_and_order(self) -> None:
        self._nb(1)["modulo"] = "01"
        self._assert_error("has pasta notebooks/01-estatistica, not the notebook folder")
        self._nb(1)["modulo"] = "99"
        self._assert_error("unknown modulo '99'")
        self._nb(1)["modulo"] = "00"
        nbs = self.catalog["notebooks"]
        nbs[1], nbs[2] = nbs[2], nbs[1]
        nbs[1]["pre_requisitos"] = []
        nbs[2]["pre_requisitos"] = []
        self._assert_error("modulo 00 out of order")

    def test_tempo_shape(self) -> None:
        for bad in ([10, 8], [0, 2], [2, 41], [2], [2.0, 4], [True, 4], "8-10"):
            self._nb(1)["tempo_estimado_horas"] = bad
            self._assert_error("tempo_estimado_horas must be [min, max] integers")

    def test_tempo_origin_against_header(self) -> None:
        self._nb(0)["tempo_estimado_horas"] = [4, 6]
        self._assert_error("differs from the header (3-4 h)")
        self._nb(0)["tempo_estimado_horas"] = [3, 4]
        self._nb(0)["tempo_origem"] = "estimativa"
        self._assert_error("declares 3-4 h, so tempo_origem must be notebook")
        self._nb(0)["tempo_origem"] = "notebook"
        self._nb(1)["tempo_origem"] = "notebook"
        self._assert_error("tempo_origem is notebook but the header declares no time")
        self._nb(1)["tempo_origem"] = "chute"
        self._assert_error("tempo_origem must be one of")

    def test_declared_tempo_spellings(self) -> None:
        cases = {
            "**Tempo estimado:** 3\u20134 horas": [3, 4],
            "**Tempo estimado**: 10-12h | **Próximo**: X": [10, 12],
            "**Pré-requisitos**: x | **Tempo**: 12-14h": [12, 14],
            "**Tempo de Estudo:** 8-10 horas": [8, 10],
            "**Tempo estimado:** 12 horas": [12, 12],
            "Sem tempo declarado aqui; o tempo de treino cai.": None,
        }
        for text, expected in cases.items():
            path = Path(self._tmpdir.name) / "t.ipynb"
            path.write_text(json.dumps(_nb_with_header(text)), encoding="utf-8")
            self.assertEqual(vn.declared_tempo(path), expected, text)

    def test_declared_tempo_only_in_header_cells(self) -> None:
        cells = [_md_cell(f"{vn.HEADER_MARKER}\n# Aula", cell_id=f"m{i}") for i in range(vn.CATALOG_HEADER_CELLS)]
        cells.append(_md_cell("**Tempo estimado:** 5 horas", cell_id="tarde"))
        path = Path(self._tmpdir.name) / "t.ipynb"
        path.write_text(json.dumps(_base_notebook(cells)), encoding="utf-8")
        self.assertIsNone(vn.declared_tempo(path))

    def test_prerequisite_rules(self) -> None:
        self._nb(1)["pre_requisitos"] = ["0_2_b"]
        self._assert_error("lists itself as pre-requisite")
        self._nb(1)["pre_requisitos"] = ["1_1_c"]
        self._assert_error("pre-requisite '1_1_c' is not a notebook listed before this one")
        self._nb(1)["pre_requisitos"] = ["0_1_a", "0_1_a"]
        self._assert_error("duplicate pre_requisitos")
        self._nb(1)["pre_requisitos"] = ["0_1_a"]
        self._nb(2)["pre_requisitos"] = ["00", "01"]
        self._assert_error("pre-requisite module 01 must be entirely before this notebook")
        self._nb(2)["pre_requisitos"] = ["05"]
        self._assert_error("pre-requisite module 05 must be entirely before this notebook")
        self._nb(2)["pre_requisitos"] = "0_1_a"
        self._assert_error("pre_requisitos must be a list of strings")
        self._nb(2)["pre_requisitos"] = []
        self._nb(2)["pre_requisitos_origem"] = "palpite"
        self._assert_error("pre_requisitos_origem must be one of")

    def test_invalid_json_catalog(self) -> None:
        (self.root / "notebooks" / vn.CATALOG_NAME).write_text("{ nao e json", encoding="utf-8")
        with mock.patch.object(vn, "ROOT", self.root), mock.patch.object(vn, "NOTEBOOK_ROOT", self.root / "notebooks"):
            errors = vn.validate_catalog(vn.iter_notebooks())
        self.assertTrue(any("invalid JSON" in e for e in errors), errors)

    def test_modulos_and_notebooks_containers(self) -> None:
        base = json.dumps(self.catalog)
        for bad in ([], {}, "00"):
            self.catalog["modulos"] = bad
            self._assert_error("modulos must be a non-empty list")
        self.catalog = json.loads(base)
        self.catalog["modulos"].append("06")
        self._assert_error("modulos[5]: must be an object")
        self.catalog = json.loads(base)
        self.catalog["notebooks"] = {"arquivo": "x"}
        self._assert_error("notebooks must be a list")

    def test_module_missing_required_key(self) -> None:
        del self.catalog["modulos"][1]["titulo"]
        self._assert_error("modulos[1]: keys must be")

    def test_tempo_with_extra_element(self) -> None:
        self._nb(1)["tempo_estimado_horas"] = [8, 10, 12]
        self._assert_error("tempo_estimado_horas must be [min, max] integers")

    def test_prerequisite_element_types(self) -> None:
        for bad in ([1], ["0_1_a", None], [["0_1_a"]]):
            self._nb(1)["pre_requisitos"] = bad
            self._assert_error("pre_requisitos must be a list of strings")

    def test_self_referencing_module_parent_terminates(self) -> None:
        import threading

        self.catalog["modulos"][0]["modulo_pai"] = "00"
        result: list = []
        worker = threading.Thread(target=lambda: result.append(self._errors()), daemon=True)
        worker.start()
        worker.join(timeout=10)
        self.assertFalse(worker.is_alive(), "validate_catalog did not terminate with a self-referencing modulo_pai")
        self.assertTrue(any("modulo_pai '00' must be a module listed before it" in e for e in result[0]), result)

    def test_module_prerequisite_from_own_unfinished_module(self) -> None:
        self._nb(1)["pre_requisitos"] = ["00"]
        self._assert_error("pre-requisite module 00 must be entirely before this notebook")

    def test_declared_tempo_ignores_code_cells(self) -> None:
        cells = [
            _md_cell(f"{vn.HEADER_MARKER}\n# Aula", cell_id="h0"),
            _code_cell('nota = "**Tempo estimado:** 5 horas"', cell_id="c1"),
        ]
        path = Path(self._tmpdir.name) / "t.ipynb"
        path.write_text(json.dumps(_base_notebook(cells)), encoding="utf-8")
        self.assertIsNone(vn.declared_tempo(path))

    def test_module_folder_outside_notebooks(self) -> None:
        base = json.dumps(self.catalog)
        first = self.catalog["modulos"][0]["pasta"].split("/", 1)[1]  # pasta real: "notebooks/<x>/../<x>" fica dentro, mas não é normalizada
        # Cada variante aponta para uma pasta que EXISTE, para isolar a regra (sem ela, is_dir() aceitaria o caminho).
        absoluto = str(self.root / "notebooks" / first)
        for pasta in (".", "notebooks", "notebooks/", "notebooks/..", "notebooks/../", "notebooks/../tools",
                      f"notebooks/./{first}", f"notebooks//{first}", f"notebooks/{first}/", f"notebooks/{first}/../{first}", absoluto):
            with self.subTest(pasta=pasta):
                self.catalog = json.loads(base)
                self.catalog["modulos"].append({"id": "07", "titulo": "Fora", "pasta": pasta})
                self._assert_error(f"pasta {pasta!r} is not a directory under notebooks/")

    def test_module_folder_symlink_escaping_notebooks(self) -> None:
        link = self.root / "notebooks" / "atalho"
        outside = self.root / "fora"
        outside.mkdir()
        link.symlink_to(outside, target_is_directory=True)
        self.catalog["modulos"].append({"id": "07", "titulo": "Fora", "pasta": "notebooks/atalho"})
        self._assert_error("pasta 'notebooks/atalho' is not a directory under notebooks/")

    def test_unhashable_values_are_reported_not_raised(self) -> None:
        base = json.dumps(self.catalog)
        cases = [
            (lambda c, v: c["modulos"][1].__setitem__("modulo_pai", v), "modulo_pai"),
            (lambda c, v: c["notebooks"][1].__setitem__("modulo", v), "unknown modulo"),
            (lambda c, v: c["notebooks"][1].__setitem__("tempo_origem", v), "tempo_origem must be one of"),
            (lambda c, v: c["notebooks"][1].__setitem__("pre_requisitos_origem", v), "pre_requisitos_origem must be one of"),
        ]
        for mutate, message in cases:
            for bad in (["00"], {"id": "00"}):
                with self.subTest(message=message, value=bad):
                    self.catalog = json.loads(base)
                    mutate(self.catalog, bad)
                    self._assert_error(message)

    def test_module_prerequisite_before_is_accepted(self) -> None:
        self._nb(3)["pre_requisitos"] = ["00", "01", "0_1_a"]
        self.assertEqual(self._errors(), [])


class ValidateReadmeTestCase(unittest.TestCase):
    """Tests for README.md link, count, and catalog consistency checks (Neon A56)."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self._tmpdir.name) / "repo"
        nb_dir = self.root / "notebooks" / "00-matematica"
        nb_dir.mkdir(parents=True)
        (self.root / "CONTRIBUTING.md").write_text("# Contributing\n", encoding="utf-8")
        self.nb_rel = "notebooks/00-matematica/0_1_a.ipynb"
        self.nb_path = self.root / self.nb_rel
        self.nb_path.write_text(json.dumps(_base_notebook()), encoding="utf-8")
        self.notebooks = [self.nb_path]
        self.valid_readme = (
            "# Repo\n\n"
            "## Estado Atual\n\n"
            "- **Notebooks:** 1\n"
            "- **Células:** 2 (1 markdown, 1 código)\n\n"
            "## Estrutura\n\n"
            "| Módulo | Pasta | Notebooks | Descrição |\n"
            "|---|---:|---:|---|\n"
            "| 00 - Matemática | `notebooks/00-matematica` | 1 | Base. |\n\n"
            "## Catálogo dos Notebooks\n\n"
            "| Notebook | Colab | Células | Descrição |\n"
            "|---|---|---:|---|\n"
            f"| [`0_1_a.ipynb`]({self.nb_rel}) | "
            f"[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)]({vn.COLAB_REPO_URL_PREFIX}{self.nb_rel}) | "
            "2 | Descricao. |\n\n"
            "Veja [`CONTRIBUTING.md`](CONTRIBUTING.md).\n"
        )

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _run_readme(self, content: str) -> list[str]:
        (self.root / "README.md").write_text(content, encoding="utf-8")
        with mock.patch.object(vn, "ROOT", self.root), mock.patch.object(vn, "NOTEBOOK_ROOT", self.root / "notebooks"):
            return vn.validate_readme(self.notebooks)

    def test_valid_readme_passes(self) -> None:
        self.assertEqual(self._run_readme(self.valid_readme), [])

        # Valid catalog row with optional title in quotes/parens, angle-bracketed paths,
        # and title on the inner Colab badge image must pass without false positives
        with_titles = (
            self.valid_readme.replace(
                f"]({self.nb_rel})", f'](<{self.nb_rel}> "Aula 01")'
            )
            .replace(
                "https://colab.research.google.com/assets/colab-badge.svg)",
                'https://colab.research.google.com/assets/colab-badge.svg "Badge")',
            )
            .replace(
                f"]({vn.COLAB_REPO_URL_PREFIX}{self.nb_rel})",
                f"](<{vn.COLAB_REPO_URL_PREFIX}{self.nb_rel}> (Colab))",
            )
            .replace(
                "](CONTRIBUTING.md)", "](<CONTRIBUTING.md> (Guia))"
            )
        )
        self.assertEqual(self._run_readme(with_titles), [])

        # Also test inner badge image title using parentheses
        with_parens_badge = self.valid_readme.replace(
            "https://colab.research.google.com/assets/colab-badge.svg)",
            "https://colab.research.google.com/assets/colab-badge.svg (Badge))",
        )
        self.assertEqual(self._run_readme(with_parens_badge), [])

    def test_broken_local_link_rejected(self) -> None:
        for link_md, expected_target in (
            ("\nVeja [falta](docs/MISSING.md).\n", "docs/MISSING.md"),
            ('\nVeja [doc](docs/MISSING_TITLE.md "Referência").\n', "docs/MISSING_TITLE.md"),
            ("\nVeja [doc2](docs/MISSING_SINGLE.md 'Ref').\n", "docs/MISSING_SINGLE.md"),
            ("\nVeja [doc3](docs/MISSING_PARENS.md (Título)).\n", "docs/MISSING_PARENS.md"),
            ('\nVeja [ang](<docs/missing file.md> "Com espaco").\n', "docs/missing file.md"),
            ("\nVeja [ang2](<docs/missing file 2.md> (Com espaco)).\n", "docs/missing file 2.md"),
        ):
            with self.subTest(link_md=link_md):
                errors = self._run_readme(self.valid_readme + link_md)
                self.assertTrue(
                    any(f"broken local link {expected_target!r}" in e for e in errors),
                    errors,
                )

        # Nested image link inside outer link must detect both broken inner image and broken outer link
        nested_md = "\n[![alt](docs/missing_img.png)](docs/missing_outer.md)\n"
        errors_nested = self._run_readme(self.valid_readme + nested_md)
        self.assertTrue(any("docs/missing_img.png" in e for e in errors_nested), errors_nested)
        self.assertTrue(any("docs/missing_outer.md" in e for e in errors_nested), errors_nested)

    def test_reference_links_and_fenced_definitions(self) -> None:
        # Broken reference-style link: [Guia quebrado][guia] + [guia]: docs/inexistente.md
        broken_ref = self.valid_readme + "\nVeja [Guia quebrado][guia].\n\n[guia]: docs/inexistente.md\n"
        errors_broken = self._run_readme(broken_ref)
        self.assertTrue(
            any("broken local link 'docs/inexistente.md'" in e for e in errors_broken),
            errors_broken,
        )

        # Broken collapsed/shortcut reference link with title in parens/single quotes
        for def_line in (
            "[guia]: docs/inexistente2.md 'Titulo'\n",
            "[guia]: <docs/inexistente 3.md> (Titulo)\n",
        ):
            with self.subTest(def_line=def_line):
                errors_col = self._run_readme(self.valid_readme + "\nVeja [guia][].\n\n" + def_line)
                self.assertTrue(any("broken local link" in e for e in errors_col), errors_col)

        # Valid case-insensitive / whitespace-normalized reference link with <...> and title
        valid_ref = (
            self.valid_readme
            + "\nVeja [Guia valido][Guia  Geral] e [CONTRIBUTING.md].\n\n"
            + '[guia geral]: <README.md> "Titulo"\n'
            + "[contributing.md]: CONTRIBUTING.md 'Contrib'\n"
        )
        self.assertEqual(self._run_readme(valid_ref), [])
        resolved_refs = vn._iter_markdown_links(
            "Veja [Guia valido][Guia  Geral] e [CONTRIBUTING.md].",
            vn._parse_reference_definitions('[guia geral]: <README.md> "Titulo"\n[contributing.md]: CONTRIBUTING.md'),
        )
        self.assertEqual(
            resolved_refs,
            [(False, "Guia valido", "README.md"), (False, "CONTRIBUTING.md", "CONTRIBUTING.md")],
        )

        # Reference definitions inside backtick or tilde fenced blocks must be ignored
        fenced_defs = (
            self.valid_readme
            + "\n```markdown\n[Guia][guia]\n[guia]: docs/inexistente.md\n```\n"
            + "\n~~~\n[guia2]: docs/inexistente_tilde.md\n~~~\n"
        )
        self.assertEqual(self._run_readme(fenced_defs), [])

    def test_mismatched_totals_and_module_count_rejected(self) -> None:
        bad_nbs = self.valid_readme.replace("**Notebooks:** 1", "**Notebooks:** 99")
        self.assertTrue(any("declared Notebooks=99, actual=1" in e for e in self._run_readme(bad_nbs)))

        bad_cells = self.valid_readme.replace("2 (1 markdown, 1 código)", "10 (6 markdown, 4 código)")
        self.assertTrue(any("declared Células=10" in e for e in self._run_readme(bad_cells)))
        with mock.patch("validate_notebooks.ENABLE_README_CELL_COUNTS", False):
            self.assertEqual(self._run_readme(bad_cells), [])

        bad_mod = self.valid_readme.replace("| 1 | Base. |", "| 3 | Base. |")
        self.assertTrue(any("declares 3 notebooks, actual=1" in e for e in self._run_readme(bad_mod)))

    def test_catalog_row_cell_count_colab_url_and_missing_notebook_rejected(self) -> None:
        bad_row_cells = self.valid_readme.replace("| 2 | Descricao. |", "| 7 | Descricao. |")
        self.assertTrue(any("declares 7 cells, actual=2" in e for e in self._run_readme(bad_row_cells)))
        with mock.patch("validate_notebooks.ENABLE_README_CELL_COUNTS", False):
            self.assertEqual(self._run_readme(bad_row_cells), [])

        bad_colab = self.valid_readme.replace(vn.COLAB_REPO_URL_PREFIX + self.nb_rel, "https://colab.research.google.com/wrong")
        self.assertTrue(any("unexpected Colab URL" in e for e in self._run_readme(bad_colab)))

        no_rows = self.valid_readme.split("| [`0_1_a.ipynb`]")[0]
        self.assertTrue(any("missing from the README catalog" in e for e in self._run_readme(no_rows)))


if __name__ == "__main__":
    unittest.main()
