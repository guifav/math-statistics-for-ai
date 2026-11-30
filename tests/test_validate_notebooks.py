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
            ]
        )
        errors = self._validate(nb_bad, notebook_names={"sample.ipynb"})
        self.assertTrue(any("references missing notebook inexistente_99.ipynb" in e for e in errors))

    def test_python_syntax_error_and_magic_bypass(self) -> None:
        nb_bad = _base_notebook(
            cells=[_header_cell(), _code_cell("def quebrada(:\n    pass", cell_id="c1", execution_count=1)]
        )
        errors = self._validate(nb_bad)
        self.assertTrue(any("Python syntax error" in e for e in errors))

        nb_magic = _base_notebook(
            cells=[
                _header_cell(),
                _code_cell("%matplotlib inline\n!echo ok", cell_id="c1", execution_count=1),
            ]
        )
        self.assertEqual(self._validate(nb_magic), [])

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
        nb_ok = _base_notebook(cells=[_header_cell(), _md_cell(fenced_py_md, cell_id="m1")])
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
            cells=[_header_cell(), _md_cell("## Introducao geral\n\nEste texto esta separado.", cell_id="m1")]
        )
        self.assertEqual(self._validate(nb_ok), [])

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
            cells=[_header_cell(), _md_cell("```python\n# passo 1\nx = 1\n```", cell_id="m1")]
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
        self.assertEqual(self._validate(_base_notebook(cells=[_header_cell(), _md_cell(clean_fence, cell_id="m1")])), [])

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
            cells=[_header_cell(), _md_cell("A integral vale F(5) - F(2) no intervalo.", cell_id="m1")]
        )
        self.assertEqual(self._validate(nb_math), [])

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

        nb_ok = _base_notebook(
            cells=[_header_cell(), _code_cell("valor = 1  # Comentario separado\nprint(valor)", cell_id="c1", execution_count=1)]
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
        nb_ok = _base_notebook(cells=[_header_cell(), _md_cell(multiline_ok, cell_id="m1")])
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
                nb = _base_notebook(cells=[_header_cell(), _md_cell(text, cell_id="m1")])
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
    # Rule 23: 'solution' tag forbidden on markdown cells
    # ------------------------------------------------------------------
    def test_rule23_forbids_solution_tag_on_markdown_and_allows_on_code(self) -> None:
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

        with mock.patch.object(vn, "ROOT", fake_root), mock.patch.object(vn, "NOTEBOOK_ROOT", fake_root / "notebooks"):
            self.assertEqual(vn.validate_repository(), [])


if __name__ == "__main__":
    unittest.main()
