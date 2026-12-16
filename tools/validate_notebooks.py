#!/usr/bin/env python3
"""Lightweight repository validation for notebook quality gates."""

from __future__ import annotations

import ast
import io
import json
import re
import sys
import tokenize
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_ROOT = ROOT / "notebooks"
HEADER_MARKER = "<!-- notebook-header -->"
LEGACY_PLACEHOLDER = "TO" "DO"
TEMP_SESSION_PATH = "/sessions" "/"
LEGACY_WORKDIR = "notebooks-math" "&statistics"
URL_SPAN_RE = re.compile(r"https?://[^\s)\]'\"<>`]+")
NOTEBOOK_REF_RE = re.compile(
    r"(?<![\w.:/\\-])((?:/|\.\.?/)*(?:[^\s/\\()\[\]\"'<>`*]+/)*(?=[^\s/\\()\[\]\"'<>`*]*\w)[^\s/\\()\[\]\"'<>`*.][^\s/\\()\[\]\"'<>`*]*\.ipynb)"
)
ABS_USER_HOME_PATH_RE = re.compile(
    r"(?<![\w.:/\-])/(?:Users|home)/[\w\u0300-\u036f.-]+(?:/|(?=['\"`\s\)\],;]|$))"
)
SURROGATE_RE = re.compile(r"[\ud800-\udfff]")
VALID_CELL_TYPES = frozenset({"code", "markdown", "raw"})
DISABLED_SKIP_TAG = "__disabled_skip_tag__"
FORBIDDEN_CELL_TAGS = frozenset({"skip-execution", DISABLED_SKIP_TAG})
BINARY_DATA_KEYS = frozenset(
    {"image/png", "image/jpeg", "application/pdf", "application/octet-stream"}
)
COLAB_REPO_URL_PREFIX = "https://colab.research.google.com/github/guifav/math-statistics-for-ai/blob/main/"
# Adiada para Onda 3 apos merge de #85-#90 e recontagem final do README.md
# (ex.: #89 alterou notebooks/05-dominios-aplicados/05D-series-temporais/5D_4_dl_series_temporais.ipynb
# de 83 para 49 celulas, tornando desatualizados os totais de celulas e a contagem da linha de 5D_4 no README.md na main@6fa07db).
ENABLE_README_CELL_COUNTS = False

# Generic placeholder phrases that indicate unfilled scaffolding. Matched case-
# insensitive. Heuristic only flags these when they appear in code cells or when
# they dominate a short markdown cell, to avoid false positives in didactic text
# that legitimately mentions things like "o seu codigo pode ser otimizado".
GENERIC_PLACEHOLDER_RE = re.compile(
    r"\b(seu\s+c[oó]digo(\s+aqui)?"
    r"|sua\s+resposta(\s+aqui)?"
    r"|complete\s+aqui"
    r"|escreva\s+sua"
    r"|substitua\s+pelo)\b",
    re.IGNORECASE,
)

# Keywords that, when present inside a "comment-only" code cell, strongly
# suggest real code was accidentally collapsed into a comment block.
CODE_KEYWORDS_IN_COMMENT_RE = re.compile(
    r"\b(def|import|from|return|class|for|while|if|elif|else|print|lambda|with|try|except)\b\s*[\(:]?"
)

# nbformat 4.5+ requires every cell to carry an id matching ^[a-zA-Z0-9_-]{1,64}\Z.
CELL_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}\Z")

# Markdown cells whose source looks like Python code (multiple top-level
# Python statements + a print/import) usually indicate a cell that was meant
# to be a code cell. They escape the existing code-only-comment heuristic
# because that heuristic only runs on code cells.
MD_CODE_KEYWORDS = re.compile(
    r"^\s*(print\s*\(|def \w+\s*\(|class \w+\s*[\(:]|import \S+|from \S+ import)",
    re.M,
)

# Heading marker glued to non-heading content on the same line (the
# newline-stripping corruption fingerprint).
COLLAPSED_HEADING_RE = re.compile(r"^#{1,6} [^\n]{6,}[a-z]{3,}[A-Z]", re.M)

# Triple-backtick fence (any language) — used to strip code blocks before
# running prose-only validators that would false-fire on `# python comment`.
FENCE_BLOCK_RE = re.compile(r"```[\s\S]*?```")

# Match a fenced block and inspect its first line for newline-stripping
# fingerprints (multiple `#` comments glued together or language tag glued to
# code on the same line as the opener). Multi-line blocks are extracted and
# only the OPENING line is examined, so legit multi-line code is safe.
FENCE_OPEN_RE = re.compile(r"```([^\n]*)")
KNOWN_FENCE_LANGS = (
    "python", "py", "bash", "sh", "shell", "sql", "json", "yaml", "toml",
    "javascript", "js", "typescript", "ts", "html", "css", "markdown", "md",
    "rust", "go", "java", "cpp", "c", "ruby", "rb", "r", "php", "swift",
    "kotlin", "scala", "perl", "lua",
)
GLUED_COMMENT_RE = re.compile(r"[a-zA-Z0-9\)\]\}]#\s*[A-Za-z]")

# Full-fence-body extraction used to inspect inner lines for residual
# corruption (the opening-line check alone misses content inside the fence).
FENCE_BODY_RE = re.compile(r"```([^\n]*)\n([\s\S]*?)```", re.MULTILINE)

# Closing paren/bracket glued to an uppercase identifier (e.g. `y.std()X_train`).
CLOSER_GLUED_UPPER_RE = re.compile(r"[\)\]][A-Z][a-zA-Z_0-9]*\s*[,=\.\(]")

# Lowercase word ending glued to an underscore-style identifier whose tuple
# eventually leads to an `=` assignment (`testey_normalized = `,
# `barX_train, X_test = split(...)`). Restricted to `=` (not bare call) so
# legit code embedded in comments like `# torch.manual_seed(42)` isn't
# flagged.
WORD_GLUED_UNDERSCORE_ID_RE = re.compile(
    r"(?<![a-zA-Z0-9_\.])[a-z]{3,}[a-zA-Z]_[a-zA-Z]\w*(?:\s*,\s*\w+)*\s*="
)

# Lowercase word glued to lowercase identifier with assignment — ambiguous
# boundary that the restorer cannot fix automatically. Flagged for human
# review (e.g. `importaresultado = B @ A`, `wordvariable = ...`).
WORD_GLUED_LOWER_ASSIGN_RE = re.compile(
    r"(?<![a-zA-Z0-9_])[a-z]{4,}[a-z][a-z_0-9]{6,}\s*=\s*[A-Za-z\d\(\[\{]"
)

# CamelCase boundary that suggests a comment-end glued to code
# (`matricialA @ B`, `decisaoIf ...`). We require a non-Camel context to
# avoid flagging legitimate compound names like `KFoldClassifier`.
LOWER_UPPER_OPERATOR_RE = re.compile(
    r"(?<![A-Z])[a-z]{4,}[A-Z](?:\s*[\*+\-/=<>%&|@,])"
)

# Comment word glued directly to a Python keyword (`sempreif `, `endwhile `).
# Restricted to a known keyword followed by an opening paren/space to avoid
# matching arbitrary identifiers.
WORD_GLUED_KEYWORD_RE = re.compile(
    r"(?<![A-Za-z0-9_])[a-z]{3,}"
    r"(?:if|while|for|return|raise|elif|else|pass|break|continue|yield|with|try|except|finally|class|def|import|from)"
    r"[ \(]"
)

def _sanitize_diagnostic_text(text: str) -> str:
    """Replace isolated Unicode surrogates so diagnostics never crash UTF-8 output."""
    if not SURROGATE_RE.search(text):
        return text
    return text.encode("utf-8", errors="backslashreplace").decode("utf-8")


# Bullet item glued to the previous line OUTSIDE a fence (e.g.
# `BPTT)- **5A_1**` or `dados?- [ ] checkbox`). The `(?<![\s])` keeps math
# `F(5) - F(2)` safe.
BULLET_GLUED_RE = re.compile(
    r"(?<![\s\-])(?<=[A-Za-z\?\.!\)])- (?:\[|[A-Za-z*])"
)

# Rules 12-13: fingerprints of the newline-stripping corruption in CODE
# cells. A collapsed code cell becomes ONE giant `#` comment line — it
# parses cleanly, executes as a no-op and silently produces no output, so
# neither ast.parse nor the markdown fence rules above catch it.
GLUED_STMT_PRINT_RE = re.compile(r"[\)\}\]]print\(")
GLUED_COMMENT_AFTER_WORD_RE = re.compile(r"[a-z]{3,}#\s*[A-Z]")
TRAILING_LOWER_WORD_RE = re.compile(r"[a-z]{3,}$")
COMMENT_STARTS_UPPER_RE = re.compile(r"^#\s*[A-Z]")
INNER_COMMENT_GLUED_HASH_RE = re.compile(
    r"(?:[A-Za-zÀ-ÿ0-9_]{2,}|[a-z0-9_])#\s*[A-Za-zÀ-ÿ0-9_]"
)

# Rule 15: residual corruption from an automated legacy-placeholder
# replacement that turned Portuguese `todo`/`todos`/`metodo` into
# `TAREFA DO ALUNO` inside normal prose or code strings (e.g.
# `TAREFA DO ALUNOS`, `METAREFA DO ALUNO`, `MUNDO TAREFA DO ALUNO`,
# `TAREFA DO ALUNO texto`, `base de TAREFA DO ALUNO ML`).
TAREFA_GLUED_OR_PLURAL_RE = re.compile(
    r"[A-Za-zÀ-ÿ]TAREFA DO ALUNO|TAREFA DO ALUNO[sS]\b"
)
TAREFA_PROSE_LEAK_RE = re.compile(
    r"\bMUNDO[ \t]+TAREFA DO ALUNO\b"
    r"|\bTAREFA DO ALUNO[ \t]+(?:o|a|os|as|texto|mundo|conjunto|modelo|vocabulario|vocabulário|range|ml)\b"
    r"|\bde[ \t]+TAREFA DO ALUNO[ \t]+[A-Za-zÀ-ÿ]"
    r"|\bcomplete[ \t]+os?[ \t]+TAREFA DO ALUNO\b",
    re.IGNORECASE,
)

# Rule 17: raw Python exercise scaffold saved in a markdown cell outside
# CommonMark fenced code blocks and outside per-block inline code spans.
# Triggers only when `TAREFA DO ALUNO` appears outside fences/inline code AND
# the same stripped text contains concrete raw Python code evidence:
#   - a raw Python assignment at start of line (`var = ...`, including `= None`),
#   - a glued/inline `= None` at end of line or before a `#` comment
#     (e.g. `ACF.= None`, `ACF.= None # TAREFA DO ALUNO`), or
#   - a top-level Python statement (`def`, `class`, `import`, `from ... import`,
#     `print(`).
# Pure markdown headings (`# TAREFA DO ALUNO: explique`, `# TAREFA DO ALUNO` +
# `# REFERENCIAS`), inline code spans (`` `x = None` ``), and fenced blocks
# (``` / ~~~ / ````, including fences indented inside list items) are allowed.
MD_RAW_ASSIGN_RE = re.compile(
    r"^\s*[A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*\s*=(?!=)", re.M
)
MD_TRAILING_NONE_ASSIGN_RE = re.compile(r"=\s*None\b[ \t]*(?:#|$)", re.M)
MD_RAW_PY_STMT_RE = re.compile(
    r"^\s*(?:def\s+\w+\s*\(|class\s+\w+\s*[\(:]|import\s+\S+|from\s+\S+\s+import\s+|print\s*\()",
    re.M,
)
COMMONMARK_FENCE_MARKER_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")
COMMONMARK_LIST_ITEM_RE = re.compile(r"^([ ]*)(?:[-+*]|\d{1,9}[.)])([ ]+|$)")
BLANK_LINE_SPLIT_RE = re.compile(r"(\n[ \t]*\n)")

# Rule 18: absolute temporary paths (`/tmp`, `/tmp/...`, `/private/tmp`,
# `/private/tmp/...`) are not portable (especially on Windows) and must not
# appear in notebook cells. Relative paths (`./tmp/...`, `../tmp/...`,
# `dir/tmp/...`), URLs (`https://example.com/tmp/...`), and sibling names
# (`/tmp_other`) are allowed.
ABS_TMP_PATH_RE = re.compile(
    r"(?<![A-Za-z0-9_.:/\-])/(?:private/)?tmp(?:/|(?=['\"`\s\)\],;]|$))"
)

# Rule 20: placeholder comments mentioning `removed` (word boundary, case-
# insensitive) in non-exercise code cells. Inspected via Python's tokenize
# module so string literals like `"# removed"` do not false-fire.
COMMENT_REMOVED_RE = re.compile(r"\bremoved\b", re.IGNORECASE)

# Rule 21: commented-out plotting or statistical distribution calls in
# non-exercise code cells (e.g. `# ax.plot(...)`, `# # contour = ax.contour(...)`,
# `# pdf = stats.norm.pdf(...)`, `# axes[0][1].plot(...)`, `# plt.plot(...)`).
# Matched against tokenize.COMMENT tokens (each starting with `#`) so multiline
# string literals do not false-fire.
COMMENTED_PLOT_OR_STATS_RE = re.compile(
    r"^#.*(?:"
    r"\b(?:ax[A-Za-z0-9_]*|axes(?:\[[^\]]+\])+|plt)\.(?:plot|contour|fill_between)"
    r"|\bstats\.[A-Za-z_]\w*\.(?:pdf|cdf|pmf)"
    r")\s*\("
)


def _strip_markdown_fences(text: str) -> str:
    """Remove CommonMark fenced code blocks (backticks or tildes, length >= 3).

    Tracks the opening fence character/length `n` and active list-item content
    indentation so nested shorter fences (``` inside ````), mismatched fence
    characters, and fences indented inside list items are handled accurately.
    """
    kept: list[str] = []
    list_indents: list[int] = []
    fence_char: str | None = None
    fence_len = 0
    fence_container_indent = 0

    for line in text.splitlines():
        expanded = line.expandtabs(4)
        stripped = expanded.lstrip(" ")
        leading = len(expanded) - len(stripped)

        if fence_char is not None:
            # CommonMark §4.5: exiting the enclosing list container closes an
            # unclosed fence and processes the dedented line outside it.
            if stripped and fence_container_indent > 0 and leading < fence_container_indent:
                fence_char = None
                fence_len = 0
                fence_container_indent = 0
            else:
                close_limit = fence_container_indent + 3
                if leading <= close_limit and stripped.startswith(fence_char * fence_len):
                    rest = stripped.lstrip(fence_char)
                    if not rest.strip(" \t"):
                        fence_char = None
                        fence_len = 0
                        fence_container_indent = 0
                continue

        if not stripped:
            kept.append(line)
            continue

        # Pop list levels that are deeper than this non-blank line's indentation.
        while list_indents and leading < list_indents[-1]:
            list_indents.pop()
        current_list_indent = list_indents[-1] if list_indents else 0

        # Check for a fenced code block opener allowed at this indentation.
        if leading <= current_list_indent + 3:
            fm = COMMONMARK_FENCE_MARKER_RE.match(stripped)
            if fm:
                marker, info = fm.group(1), fm.group(2)
                # CommonMark §4.5: backtick fence info strings cannot contain '`'.
                if not (marker[0] == "`" and "`" in info):
                    fence_char = marker[0]
                    fence_len = len(marker)
                    fence_container_indent = current_list_indent
                    continue

            # Track list-item content indentation for nested fences.
            lm = COMMONMARK_LIST_ITEM_RE.match(expanded)
            if lm:
                content_indent = len(lm.group(0)) + (0 if lm.group(2) else 1)
                list_indents.append(content_indent)

        kept.append(line)

    return "\n".join(kept)


def _strip_inline_code_in_block(block: str) -> str:
    """Remove CommonMark inline code spans (`...`, ``...``) within one block."""
    out: list[str] = []
    i = 0
    n = len(block)
    while i < n:
        if block[i] == "`":
            j = i
            while j < n and block[j] == "`":
                j += 1
            tick_len = j - i
            k = j
            closed = False
            while k < n:
                if block[k] == "`":
                    m = k
                    while m < n and block[m] == "`":
                        m += 1
                    if m - k == tick_len:
                        out.append(" ")
                        i = m
                        closed = True
                        break
                    k = m
                else:
                    k += 1
            if not closed:
                out.append(block[i:j])
                i = j
        else:
            out.append(block[i])
            i += 1
    return "".join(out)


def _strip_markdown_inline_code(text: str) -> str:
    """Remove CommonMark inline code spans per blank-line-separated block.

    Isolating blocks prevents an unmatched backtick in one paragraph from
    pairing with a backtick in a later paragraph and masking code between them.
    """
    parts = BLANK_LINE_SPLIT_RE.split(text)
    return "".join(
        part if idx % 2 == 1 else _strip_inline_code_in_block(part)
        for idx, part in enumerate(parts)
    )


def _md_has_raw_exercise_scaffold(text: str) -> bool:
    """Rule 17: detect raw Python exercise scaffolds saved as markdown."""
    plain = _strip_markdown_inline_code(_strip_markdown_fences(text))
    if "TAREFA DO ALUNO" not in plain:
        return False

    return bool(
        MD_RAW_ASSIGN_RE.search(plain)
        or MD_TRAILING_NONE_ASSIGN_RE.search(plain)
        or MD_RAW_PY_STMT_RE.search(plain)
    )


def _first_line_has_glued_lang(first_line: str) -> bool:
    """Detect `lang` glued to identifier on a fence opener.

    Returns True only when the line starts with a known language name and
    is *immediately* followed by another letter/underscore — i.e. the lang
    tag was concatenated to code by the newline-stripping corruption.

    Languages are tested longest-first so that `python` is matched before
    `py` and we never report a false positive on a clean `python` opener.
    """
    for lang in sorted(KNOWN_FENCE_LANGS, key=len, reverse=True):
        if first_line.startswith(lang):
            rest = first_line[len(lang):]
            if not rest:
                return False
            return rest[0].isalpha() or rest[0] == "_"
    return False


def _non_empty_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def _is_comment_only_code(text: str) -> bool:
    """Heuristic: detect code cells that are entirely commented out.

    Returns True only when at least 3 non-empty lines exist AND every non-empty
    line starts with '#'. Short comment-only cells (1-2 lines) are allowed as
    they often serve as legitimate section markers. We also require that the
    comment block looks like real code (long line or contains code keywords),
    otherwise prose-only `# Configuracao de parametros` cells would be flagged.
    """
    lines = _non_empty_lines(text)
    if len(lines) < 3:
        return False
    if not all(line.lstrip().startswith("#") for line in lines):
        return False
    # Require evidence that real code is hidden inside the comments.
    if any(len(line) >= 80 for line in lines):
        return True
    joined = "\n".join(lines)
    return bool(CODE_KEYWORDS_IN_COMMENT_RE.search(joined))


def _is_collapsed_code(text: str) -> bool:
    """Heuristic for rule 12: code cell collapsed into a single comment line.

    Requires exactly one non-empty line, starting with '#', suspiciously long
    (>100 chars) and still carrying code/comment markers inside (`print(`,
    an assignment, or a second `#`). Legit one-line section markers are short
    and carry none of those.
    """
    lines = _non_empty_lines(text)
    if len(lines) != 1:
        return False
    line = lines[0]
    if not line.lstrip().startswith("#") or len(line) <= 100:
        return False
    return "print(" in line or " = " in line or line.count("#") >= 2


def _cell_tags(cell: dict) -> list[str]:
    """Return string tags from a cell dictionary safely."""
    meta = cell.get("metadata")
    if not isinstance(meta, dict):
        return []
    tags = meta.get("tags")
    if not isinstance(tags, list):
        return []
    return [t for t in tags if isinstance(t, str)]


def _check_execution_hygiene(path: Path, cells: list) -> list[str]:
    """Rule 14: committed outputs must come from one clean top-to-bottom run.

    The repo contract (tools/run_notebooks.py) executes every code cell in
    order; exercise-only scaffolds consume an execution slot but have their
    outputs/execution_count erased afterwards. So, walking code cells in
    order, each non-scaffold cell must carry exactly the next counter value.
    Empty code cells without the 'solution' tag are skipped by the executor
    and consume nothing.
    """
    errors: list[str] = []
    expected = 1
    for idx, cell in enumerate(cells, 1):
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        tags = _cell_tags(cell)
        if not source_text(cell).strip() and "solution" not in tags:
            continue
        scaffold = "exercise" in tags and "solution" not in tags
        ec = cell.get("execution_count")
        if scaffold:
            if ec is not None:
                errors.append(
                    f"{path}: cell {idx}: exercise scaffold must not carry execution_count"
                )
            expected += 1
            continue
        if ec is None:
            errors.append(
                f"{path}: cell {idx}: code cell without execution_count "
                f"(not part of the committed top-to-bottom run)"
            )
            expected += 1
            continue
        if not _is_int(ec) or ec < 1:
            errors.append(
                f"{path}: cell {idx}: invalid execution_count {ec!r} "
                f"(must be a positive integer)"
            )
            expected += 1
            continue
        if ec != expected:
            errors.append(
                f"{path}: cell {idx}: execution_count {ec} != expected {expected} "
                f"(committed run is not a clean top-to-bottom execution)"
            )
            expected = ec + 1
            continue
        expected += 1
    return errors


def _is_stub_solution(cell: dict, text: str) -> bool:
    """Heuristic: detect solution-tagged code cells that are empty/stubs."""
    tags = _cell_tags(cell)
    if "solution" not in tags:
        return False
    lines = _non_empty_lines(text)
    if not lines:
        return True
    if len(lines) > 3:
        return False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        if stripped in {"pass", "return", "..."}:
            continue
        if re.fullmatch(r"return\s+.*", stripped) and "..." in stripped:
            continue
        if re.fullmatch(r"print\s*\(.*\)", stripped):
            continue
        if "resolvida" in stripped.lower() and "..." in stripped:
            continue
        return False
    return True


def _has_generic_placeholder(cell_type: str, text: str) -> bool:
    """Heuristic for rule 4. Only flags clear scaffolding placeholders.

    - In code cells: any match counts (these almost never appear in real code).
    - In markdown cells: only flag when the placeholder dominates a short cell
      (<= 2 non-empty lines), to avoid false positives in didactic prose.
    """
    match = GENERIC_PLACEHOLDER_RE.search(text)
    if not match:
        return False
    if cell_type == "code":
        return True
    lines = _non_empty_lines(text)
    return len(lines) <= 2


def iter_notebooks() -> list[Path]:
    return sorted(NOTEBOOK_ROOT.rglob("*.ipynb"))


def source_text(cell: dict) -> str:
    source = cell.get("source", "")
    if isinstance(source, list):
        return "".join(part for part in source if isinstance(part, str))
    if source is None:
        return ""
    return source if isinstance(source, str) else str(source)


def should_parse_python(source: str) -> bool:
    stripped = source.lstrip()
    return not stripped.startswith(("%", "!", "%%"))


def _check_exercise_solution_completeness(path: Path, cells: list) -> list[str]:
    """Rule 5: every contiguous 'exercise' group must be followed by a 'solution' cell.

    A group is a run of consecutive cells with tag 'exercise'. We look for a
    'solution'-tagged cell in the next 3 cells after the group (dual tags
    carrying both 'exercise' and 'solution' are forbidden by Rule 19).
    Missing solutions are reported with the group's cell range for easy triage.
    """
    errors: list[str] = []
    n = len(cells)
    i = 0
    while i < n:
        cell = cells[i]
        tags = _cell_tags(cell) if isinstance(cell, dict) else []
        if "exercise" not in tags:
            i += 1
            continue
        start = i
        while i < n and isinstance(cells[i], dict) and "exercise" in _cell_tags(cells[i]):
            i += 1
        end_exclusive = i
        has_solution = False
        for k in range(end_exclusive, min(end_exclusive + 3, n)):
            k_cell = cells[k]
            if not isinstance(k_cell, dict):
                continue
            k_tags = _cell_tags(k_cell)
            if "solution" in k_tags and "exercise" not in k_tags and k_cell.get("cell_type") == "code":
                has_solution = True
                break
        if not has_solution:
            rng = f"{start + 1}" if end_exclusive - start == 1 else f"{start + 1}..{end_exclusive}"
            errors.append(
                f"{path}: exercise group at cell {rng} has no adjacent 'solution' cell "
                f"(must appear within 3 cells after the exercise group)"
            )
    return errors


def _md_looks_like_python(text: str) -> bool:
    """Heuristic for rule 6: markdown cell containing raw Python code.

    Triggers when the cell has 2+ Python-style top-level statements AND no
    triple-backtick fence framing them. Such cells should be code cells (or
    wrapped in a fence) — leaving them as markdown breaks rendering and hides
    the code from execution.
    """
    if "```" in text:
        return False
    hits = MD_CODE_KEYWORDS.findall(text)
    return len(hits) >= 2


PYTHON_CELL_MAGICS = frozenset({"%%time", "%%timeit", "%%capture", "%%python", "%%python3"})
LINE_MAGIC_RE = re.compile(r"^(?:%[A-Za-z_]\w*(?:\s|$)|!)")
LINE_MAGIC_ASSIGN_RE = re.compile(
    r"^([ \t]*)(.+?)(?<![=!<>])=[ \t]*(?:![^\n]*|%[A-Za-z_]\w*(?:[ \t][^\n]*)?)\r?\n?\Z"
)


def _scan_line_syntax_state(
    line: str,
    in_triple: str | None,
    in_single: str | None,
    bracket_depth: int,
) -> tuple[str | None, str | None, int, bool]:
    """Track triple-quoted/single-quoted string state, brackets, and line continuation.

    Ignores quotes, brackets, and backslashes inside `#` comments and string
    literals so continuation lines starting with `%` (modulo operator) or lines
    inside multiline / backslash-continued strings are never misidentified as
    IPython line magics.
    """
    i = 0
    n = len(line)
    saw_comment = False
    while i < n:
        ch = line[i]
        if in_triple is not None:
            if ch == "\\":
                i += 2
                continue
            if line.startswith(in_triple, i):
                in_triple = None
                i += 3
                continue
            i += 1
            continue
        if in_single is not None:
            if ch == "\\":
                i += 2
                continue
            if ch == in_single:
                in_single = None
            i += 1
            continue
        if ch == "#":
            saw_comment = True
            break
        if ch in ("'", '"'):
            if line.startswith(ch * 3, i):
                in_triple = ch * 3
                i += 3
                continue
            in_single = ch
            i += 1
            continue
        if ch in "([{":
            bracket_depth += 1
        elif ch in ")]}":
            bracket_depth = max(0, bracket_depth - 1)
        i += 1
    raw = line.rstrip("\r\n")
    trailing_bs = len(raw) - len(raw.rstrip("\\"))
    if in_single is not None and trailing_bs % 2 == 0:
        in_single = None
    ends_with_backslash = (
        in_triple is None
        and in_single is None
        and not saw_comment
        and trailing_bs % 2 == 1
    )
    return in_triple, in_single, bracket_depth, ends_with_backslash


def _prepare_python_source(text: str) -> str | None:
    """Prepare a code cell for Python tokenize/AST inspection.

    - Python-body cell magics (`%%time`, `%%timeit`, `%%capture`, `%%python`,
      `%%python3`): strips the `%%...` directive line (replacing with a blank
      line to preserve 1-based line numbers) and parses the body as Python.
    - Non-Python cell magics (`%%bash`, `%%sh`, `%%sql`, `%%html`, `%%writefile`,
      etc.): returns None so callers skip Python tokenize/AST checks without
      false-firing on non-Python scripts.
    - Line magics (`%<ident>` or `!`) at statement level (outside multiline
      strings, outside open brackets, and not following a `\\` continuation):
      top-level lines are replaced by blank lines; indented lines are replaced
      by `<indent>pass` so enclosing blocks (`if profiling:\\n    %timeit ...`)
      stay valid Python.
    """
    lines = text.splitlines(keepends=True)
    if not lines:
        return text

    start_idx = 0
    for idx, line in enumerate(lines):
        if line.strip():
            start_idx = idx
            break
    else:
        return text

    first_stripped = lines[start_idx].lstrip()
    if first_stripped.startswith("%%"):
        magic_name = first_stripped.split()[0].lower()
        if magic_name not in PYTHON_CELL_MAGICS:
            return None
        lines[start_idx] = "\n" if lines[start_idx].endswith("\n") else ""

    candidate = "".join(lines)
    try:
        ast.parse(candidate)
        return candidate
    except (SyntaxError, UnicodeEncodeError, ValueError):
        pass

    def _ends_with_odd_backslashes(s: str) -> bool:
        raw = s.rstrip("\r\n")
        return (len(raw) - len(raw.rstrip("\\"))) % 2 == 1

    out: list[str] = []
    in_triple: str | None = None
    in_single: str | None = None
    bracket_depth = 0
    prev_backslash = False
    skip_magic_continuations = False
    for line in lines:
        if skip_magic_continuations:
            newline = "\n" if line.endswith("\n") else ""
            out.append(newline)
            skip_magic_continuations = _ends_with_odd_backslashes(line)
            prev_backslash = False
            continue
        stripped = line.lstrip()
        magic_assign = None
        if (
            in_triple is None
            and in_single is None
            and bracket_depth == 0
            and not prev_backslash
            and not stripped.startswith("#")
        ):
            if LINE_MAGIC_RE.match(stripped):
                newline = "\n" if line.endswith("\n") else ""
                indent = line[: len(line) - len(line.lstrip(" \t"))]
                out.append(f"{indent}pass{newline}" if indent else newline)
                prev_backslash = False
                skip_magic_continuations = _ends_with_odd_backslashes(line)
                continue
            m_assign = LINE_MAGIC_ASSIGN_RE.match(line)
            if m_assign:
                indent, lhs = m_assign.group(1), m_assign.group(2).strip()
                try:
                    ast.parse(f"{lhs} = None")
                    magic_assign = (indent, lhs)
                except (SyntaxError, UnicodeEncodeError, ValueError):
                    magic_assign = None
        if magic_assign is not None:
            newline = "\n" if line.endswith("\n") else ""
            indent, lhs = magic_assign
            out.append(f"{indent}{lhs} = None{newline}")
            prev_backslash = False
            skip_magic_continuations = _ends_with_odd_backslashes(line)
        else:
            out.append(line)
            in_triple, in_single, bracket_depth, prev_backslash = _scan_line_syntax_state(
                line, in_triple, in_single, bracket_depth
            )
    return "".join(out)


def _iter_python_comments(text: str) -> list[tuple[str, bool]]:
    """Extract real Python comments as `(comment_text, is_full_line)` pairs.

    Returns `[]` for non-Python cell magics (`%%bash`, `%%sql`, etc.). For
    Python cells (including line-magics and Python cell-magics), tokenizes the
    prepared source so string literals are ignored and full-line vs inline
    comments are distinguished via `tok.line[:tok.start[1]].strip() == ""`.
    Falls back to comment-only lines on broken syntax (`TokenError`).
    """
    prepared = _prepare_python_source(text)
    if prepared is None:
        return []
    try:
        comments: list[tuple[str, bool]] = []
        for tok in tokenize.generate_tokens(io.StringIO(prepared).readline):
            if tok.type == tokenize.COMMENT:
                is_full_line = tok.line[: tok.start[1]].strip() == ""
                comments.append((tok.string.strip(), is_full_line))
        return comments
    except (tokenize.TokenError, IndentationError, UnicodeEncodeError, ValueError):
        return [
            (line.strip(), True)
            for line in prepared.splitlines()
            if line.lstrip().startswith("#")
        ]


def _find_removed_comment(text: str) -> str | None:
    """Rule 20(a): detect Python comments (full-line or inline) containing `removed`."""
    for comment, _ in _iter_python_comments(text):
        if COMMENT_REMOVED_RE.search(comment):
            return comment
    return None


def _is_constant_print_only(tree: ast.Module) -> bool:
    """Rule 20(b): detect code cells whose AST body is only literal-constant print() calls.

    Ignores a leading module docstring (`ast.Expr(ast.Constant(str))`). Requires
    at least one remaining statement, and every remaining statement must be a
    `print(...)` call whose positional arguments and named keyword values
    (`kw.arg is not None`) are all literal `ast.Constant` nodes. Dynamic kwargs
    (e.g. `file=buf`, `**opts`), `BinOp` constants (`"-" * 40`), f-strings
    (`ast.JoinedStr`), variables, and nested calls are allowed.
    """
    body = list(tree.body)
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]
    if not body:
        return False
    for stmt in body:
        if not isinstance(stmt, ast.Expr):
            return False
        call = stmt.value
        if not isinstance(call, ast.Call):
            return False
        if not (isinstance(call.func, ast.Name) and call.func.id == "print"):
            return False
        if not all(isinstance(arg, ast.Constant) for arg in call.args):
            return False
        for kw in call.keywords:
            if kw.arg is None or not isinstance(kw.value, ast.Constant):
                return False
    return True


def _find_commented_plot_or_stats(text: str) -> str | None:
    """Rule 21: detect full-line commented-out plot or scipy.stats calculation tokens."""
    for comment, is_full_line in _iter_python_comments(text):
        if is_full_line and COMMENTED_PLOT_OR_STATS_RE.search(comment):
            return comment
    return None


def _extract_bound_names(target: ast.AST) -> set[str]:
    """Return variable names directly rebound by an assignment/loop target."""
    if isinstance(target, ast.Name):
        return {target.id}
    if isinstance(target, (ast.Tuple, ast.List)):
        names: set[str] = set()
        for elt in target.elts:
            names |= _extract_bound_names(elt)
        return names
    if isinstance(target, ast.Starred):
        return _extract_bound_names(target.value)
    return set()


def _extract_pattern_names(pattern: ast.AST) -> set[str]:
    """Return variable names bound by a match-case pattern."""
    names: set[str] = set()
    for node in ast.walk(pattern):
        name = getattr(node, "name", None)
        if isinstance(name, str):
            names.add(name)
        rest = getattr(node, "rest", None)
        if isinstance(rest, str):
            names.add(rest)
    return names


def _is_irrefutable_pattern(pattern: ast.AST) -> bool:
    """Return True if a match-case pattern matches any value (PEP 634)."""
    if hasattr(ast, "MatchAs") and isinstance(pattern, ast.MatchAs):
        return pattern.pattern is None or _is_irrefutable_pattern(pattern.pattern)
    if hasattr(ast, "MatchOr") and isinstance(pattern, ast.MatchOr):
        return any(_is_irrefutable_pattern(p) for p in pattern.patterns)
    return False


def _collect_function_arg_names(args: ast.arguments) -> set[str]:
    names = {a.arg for a in args.posonlyargs}
    names.update(a.arg for a in args.args)
    names.update(a.arg for a in args.kwonlyargs)
    if args.vararg:
        names.add(args.vararg.arg)
    if args.kwarg:
        names.add(args.kwarg.arg)
    return names


def _collect_nested_scope_info(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
) -> tuple[set[str], set[str]]:
    """Return `(shadowed_names, nonlocal_names)` for a nested function body.

    In Python:
    - `global x` binds `x` to module globals, shadowing enclosing `forward()` params.
    - Any local assignment (unless declared `nonlocal`) shadows enclosing params.
    - Only `nonlocal x` preserves reference/write access to enclosing `forward()` params.
    """
    arg_names = _collect_function_arg_names(fn.args)
    assigned: set[str] = set()
    globals_decl: set[str] = set()
    nonlocals_decl: set[str] = set()

    def collect_named_exprs(node: ast.AST) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            return
        if isinstance(node, ast.NamedExpr):
            assigned.add(node.target.id)
        for child in ast.iter_child_nodes(node):
            collect_named_exprs(child)

    def walk_scope(stmts: list[ast.stmt]) -> None:
        for stmt in stmts:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                assigned.add(stmt.name)
                continue
            if isinstance(stmt, ast.ClassDef):
                assigned.add(stmt.name)
                continue
            if isinstance(stmt, ast.Global):
                globals_decl.update(stmt.names)
                continue
            if isinstance(stmt, ast.Nonlocal):
                nonlocals_decl.update(stmt.names)
                continue
            if isinstance(stmt, ast.Assign):
                for t in stmt.targets:
                    assigned.update(_extract_bound_names(t))
                collect_named_exprs(stmt.value)
            elif isinstance(stmt, ast.AnnAssign):
                if isinstance(stmt.target, ast.Name):
                    assigned.add(stmt.target.id)
                if stmt.value is not None:
                    collect_named_exprs(stmt.value)
            elif isinstance(stmt, ast.AugAssign):
                assigned.update(_extract_bound_names(stmt.target))
                collect_named_exprs(stmt.value)
            elif isinstance(stmt, ast.Delete):
                for t in stmt.targets:
                    assigned.update(_extract_bound_names(t))
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                collect_named_exprs(stmt.iter)
                assigned.update(_extract_bound_names(stmt.target))
                walk_scope(stmt.body)
                walk_scope(stmt.orelse)
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    collect_named_exprs(item.context_expr)
                    if item.optional_vars is not None:
                        assigned.update(_extract_bound_names(item.optional_vars))
                walk_scope(stmt.body)
            elif isinstance(stmt, ast.If):
                collect_named_exprs(stmt.test)
                walk_scope(stmt.body)
                walk_scope(stmt.orelse)
            elif isinstance(stmt, ast.While):
                collect_named_exprs(stmt.test)
                walk_scope(stmt.body)
                walk_scope(stmt.orelse)
            elif isinstance(stmt, ast.Try) or (hasattr(ast, "TryStar") and isinstance(stmt, ast.TryStar)):
                walk_scope(stmt.body)
                for handler in stmt.handlers:
                    if handler.name:
                        assigned.add(handler.name)
                    walk_scope(handler.body)
                walk_scope(stmt.orelse)
                walk_scope(stmt.finalbody)
            elif hasattr(ast, "Match") and isinstance(stmt, ast.Match):
                collect_named_exprs(stmt.subject)
                for case in stmt.cases:
                    assigned.update(_extract_pattern_names(case.pattern))
                    if case.guard is not None:
                        collect_named_exprs(case.guard)
                    walk_scope(case.body)
            elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                for alias in stmt.names:
                    assigned.add(alias.asname or alias.name.split(".")[0])
            else:
                collect_named_exprs(stmt)

    walk_scope(fn.body)
    shadowed = arg_names | globals_decl | (assigned - nonlocals_decl)
    effective_nonlocals = nonlocals_decl - arg_names - globals_decl
    return shadowed, effective_nonlocals


def _merge_closure_maps(
    maps: list[dict[str, tuple[set[str], set[str]]]],
) -> dict[str, tuple[set[str], set[str]]]:
    """Merge closure summaries across converging control-flow branches."""
    if not maps:
        return {}
    all_keys: set[str] = set()
    for m in maps:
        all_keys.update(m.keys())
    merged: dict[str, tuple[set[str], set[str]]] = {}
    for key in all_keys:
        present = [m[key] for m in maps if key in m]
        reads = set().union(*(r for r, _ in present))
        if len(present) == len(maps):
            writes = set.intersection(*(w for _, w in present))
        else:
            writes = set()
        merged[key] = (reads, writes)
    return merged


def _analyze_body_param_flow(
    body: list[ast.stmt],
    tracked_params: set[str],
    initial_closures: dict[str, tuple[set[str], set[str]]] | None = None,
) -> tuple[bool, set[str], bool, list[set[str]]]:
    """Run flow- and scope-sensitive analysis on `body` for `tracked_params`.

    Returns `(read_any, out_live, falls_through, return_lives)`:
    - `read_any`: True if any original parameter in `tracked_params` may be read
      while still live (including through called/escaping closures).
    - `out_live`: parameters still live when `body` falls through.
    - `falls_through`: False if all paths terminate (`return`/`raise`/`break`/`continue`).
    - `return_lives`: list of live-param sets observed at each `return` statement.
    """
    found = False
    return_lives: list[set[str]] = []

    def summarize_lambda(
        lam: ast.Lambda,
        outer_closures: dict[str, tuple[set[str], set[str]]],
    ) -> set[str]:
        shadowed = _collect_function_arg_names(lam.args)
        candidates = tracked_params - shadowed
        reads: set[str] = set()
        for param in candidates:
            sub_closures = {k: v for k, v in outer_closures.items() if k not in shadowed}
            read_p, _, _, _ = _analyze_body_param_flow(
                [ast.Return(value=lam.body)], {param}, sub_closures
            )
            if read_p:
                reads.add(param)
        return reads

    def summarize_nested_fn(
        fn: ast.FunctionDef | ast.AsyncFunctionDef,
        outer_closures: dict[str, tuple[set[str], set[str]]],
    ) -> tuple[set[str], set[str]]:
        shadowed, nonlocals_decl = _collect_nested_scope_info(fn)
        candidates = tracked_params - shadowed
        reads: set[str] = set()
        guaranteed_writes: set[str] = set()
        sub_closures = {k: v for k, v in outer_closures.items() if k not in shadowed}
        for param in candidates:
            read_p, out_p, falls_p, ret_lives_p = _analyze_body_param_flow(
                fn.body, {param}, sub_closures
            )
            if read_p:
                reads.add(param)
            if param in nonlocals_decl:
                normal_exits = list(ret_lives_p)
                if falls_p:
                    normal_exits.append(out_p)
                if normal_exits and all(param not in exit_live for exit_live in normal_exits):
                    guaranteed_writes.add(param)
        return reads, guaranteed_writes

    def check_target_loads(
        target: ast.AST,
        live: set[str],
        closures: dict[str, tuple[set[str], set[str]]],
    ) -> None:
        if isinstance(target, (ast.Tuple, ast.List)):
            for elt in target.elts:
                check_target_loads(elt, live, closures)
        elif isinstance(target, ast.Starred):
            check_target_loads(target.value, live, closures)
        elif isinstance(target, ast.Attribute):
            check_expr(target.value, live, closures)
        elif isinstance(target, ast.Subscript):
            check_expr(target.value, live, closures)
            check_expr(target.slice, live, closures)

    def check_expr(
        expr: ast.AST | None,
        live: set[str],
        closures: dict[str, tuple[set[str], set[str]]],
    ) -> None:
        nonlocal found
        if expr is None:
            return
        if isinstance(expr, ast.Name):
            if isinstance(expr.ctx, ast.Load):
                if expr.id in live:
                    found = True
                if expr.id in closures:
                    free_reads, _ = closures[expr.id]
                    if free_reads & live:
                        found = True
            return
        if isinstance(expr, ast.Call):
            if isinstance(expr.func, ast.Name) and expr.func.id in closures:
                for arg in expr.args:
                    check_expr(arg, live, closures)
                for kw in expr.keywords:
                    check_expr(kw.value, live, closures)
                free_reads, nonlocal_writes = closures[expr.func.id]
                if free_reads & live:
                    found = True
                if nonlocal_writes:
                    live.difference_update(nonlocal_writes)
                return
            check_expr(expr.func, live, closures)
            for arg in expr.args:
                check_expr(arg, live, closures)
            for kw in expr.keywords:
                check_expr(kw.value, live, closures)
            return
        if isinstance(expr, ast.Lambda):
            # Anonymous / escaping lambda evaluated in place (defaults + captured body)
            for default in expr.args.defaults:
                check_expr(default, live, closures)
            for default in expr.args.kw_defaults:
                check_expr(default, live, closures)
            arg_names = _collect_function_arg_names(expr.args)
            inner_live = live - arg_names
            inner_closures = {k: v for k, v in closures.items() if k not in arg_names}
            check_expr(expr.body, inner_live, inner_closures)
            return
        if isinstance(expr, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            comp_live = set(live)
            comp_closures = dict(closures)
            for gen in expr.generators:
                check_expr(gen.iter, comp_live, comp_closures)
                check_target_loads(gen.target, comp_live, comp_closures)
                bound = _extract_bound_names(gen.target)
                comp_live -= bound
                for name in bound:
                    comp_closures.pop(name, None)
                for if_clause in gen.ifs:
                    check_expr(if_clause, comp_live, comp_closures)
            if isinstance(expr, ast.DictComp):
                check_expr(expr.key, comp_live, comp_closures)
                check_expr(expr.value, comp_live, comp_closures)
            else:
                check_expr(expr.elt, comp_live, comp_closures)
            return
        if isinstance(expr, ast.BoolOp):
            for val in expr.values:
                check_expr(val, set(live), closures)
            return
        if isinstance(expr, ast.IfExp):
            check_expr(expr.test, live, closures)
            check_expr(expr.body, set(live), closures)
            check_expr(expr.orelse, set(live), closures)
            return
        if isinstance(expr, ast.NamedExpr):
            check_expr(expr.value, live, closures)
            live.discard(expr.target.id)
            return
        for child in ast.iter_child_nodes(expr):
            check_expr(child, live, closures)

    def check_stmts(
        stmts: list[ast.stmt],
        live: set[str],
        closures: dict[str, tuple[set[str], set[str]]],
    ) -> tuple[set[str], bool, dict[str, tuple[set[str], set[str]]]]:
        nonlocal found
        cur = set(live)
        cur_closures = dict(closures)
        for stmt in stmts:
            if isinstance(stmt, ast.Return):
                check_expr(stmt.value, cur, cur_closures)
                return_lives.append(set(cur))
                return set(), False, cur_closures
            if isinstance(stmt, ast.Raise):
                check_expr(stmt.exc, cur, cur_closures)
                check_expr(stmt.cause, cur, cur_closures)
                return set(), False, cur_closures
            if isinstance(stmt, (ast.Break, ast.Continue)):
                return set(), False, cur_closures

            if isinstance(stmt, ast.Assign):
                if (
                    len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and isinstance(stmt.value, ast.Lambda)
                ):
                    for default in stmt.value.args.defaults:
                        check_expr(default, cur, cur_closures)
                    for default in stmt.value.args.kw_defaults:
                        check_expr(default, cur, cur_closures)
                    reads = summarize_lambda(stmt.value, cur_closures)
                    target_name = stmt.targets[0].id
                    cur.discard(target_name)
                    cur_closures[target_name] = (reads, set())
                else:
                    check_expr(stmt.value, cur, cur_closures)
                    for target in stmt.targets:
                        check_target_loads(target, cur, cur_closures)
                        bound = _extract_bound_names(target)
                        cur -= bound
                        for name in bound:
                            cur_closures.pop(name, None)
            elif isinstance(stmt, ast.AnnAssign):
                if stmt.value is not None:
                    if isinstance(stmt.target, ast.Name) and isinstance(stmt.value, ast.Lambda):
                        for default in stmt.value.args.defaults:
                            check_expr(default, cur, cur_closures)
                        for default in stmt.value.args.kw_defaults:
                            check_expr(default, cur, cur_closures)
                        reads = summarize_lambda(stmt.value, cur_closures)
                        cur.discard(stmt.target.id)
                        cur_closures[stmt.target.id] = (reads, set())
                    else:
                        check_expr(stmt.value, cur, cur_closures)
                        check_target_loads(stmt.target, cur, cur_closures)
                        bound = _extract_bound_names(stmt.target)
                        cur -= bound
                        for name in bound:
                            cur_closures.pop(name, None)
            elif isinstance(stmt, ast.AugAssign):
                if isinstance(stmt.target, ast.Name):
                    if stmt.target.id in cur:
                        found = True
                    cur_closures.pop(stmt.target.id, None)
                else:
                    check_target_loads(stmt.target, cur, cur_closures)
                check_expr(stmt.value, cur, cur_closures)
            elif isinstance(stmt, ast.Delete):
                for target in stmt.targets:
                    check_target_loads(target, cur, cur_closures)
                    bound = _extract_bound_names(target)
                    cur -= bound
                    for name in bound:
                        cur_closures.pop(name, None)
            elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in stmt.decorator_list:
                    check_expr(dec, cur, cur_closures)
                for default in stmt.args.defaults:
                    check_expr(default, cur, cur_closures)
                for default in stmt.args.kw_defaults:
                    check_expr(default, cur, cur_closures)
                reads, writes = summarize_nested_fn(stmt, cur_closures)
                if stmt.decorator_list and (reads & cur):
                    found = True
                cur.discard(stmt.name)
                cur_closures[stmt.name] = (reads, writes)
            elif isinstance(stmt, ast.ClassDef):
                for dec in stmt.decorator_list:
                    check_expr(dec, cur, cur_closures)
                for base in stmt.bases:
                    check_expr(base, cur, cur_closures)
                for kw in stmt.keywords:
                    check_expr(kw.value, cur, cur_closures)
                check_stmts(stmt.body, set(cur), dict(cur_closures))
                cur.discard(stmt.name)
                cur_closures.pop(stmt.name, None)
            elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                for alias in stmt.names:
                    bound_name = alias.asname or alias.name.split(".")[0]
                    cur.discard(bound_name)
                    cur_closures.pop(bound_name, None)
            elif isinstance(stmt, ast.If):
                check_expr(stmt.test, cur, cur_closures)
                then_live, then_falls, then_cl = check_stmts(stmt.body, set(cur), dict(cur_closures))
                else_live, else_falls, else_cl = check_stmts(stmt.orelse, set(cur), dict(cur_closures))
                continuing_lives: list[set[str]] = []
                continuing_cls: list[dict[str, tuple[set[str], set[str]]]] = []
                if then_falls:
                    continuing_lives.append(then_live)
                    continuing_cls.append(then_cl)
                if else_falls:
                    continuing_lives.append(else_live)
                    continuing_cls.append(else_cl)
                if not continuing_lives:
                    return set(), False, cur_closures
                cur = set().union(*continuing_lives)
                cur_closures = _merge_closure_maps(continuing_cls)
            elif isinstance(stmt, (ast.For, ast.AsyncFor)):
                check_expr(stmt.iter, cur, cur_closures)
                body_live = set(cur)
                body_cl = dict(cur_closures)
                check_target_loads(stmt.target, body_live, body_cl)
                bound = _extract_bound_names(stmt.target)
                body_live -= bound
                for name in bound:
                    body_cl.pop(name, None)
                after_body, body_falls, after_body_cl = check_stmts(stmt.body, body_live, body_cl)
                pre_else_live = set(cur) | (after_body if body_falls else set())
                pre_else_cl = (
                    _merge_closure_maps([cur_closures, after_body_cl])
                    if body_falls
                    else dict(cur_closures)
                )
                after_else, else_falls, after_else_cl = check_stmts(stmt.orelse, pre_else_live, pre_else_cl)
                cur = pre_else_live | (after_else if else_falls else set())
                cur_closures = (
                    _merge_closure_maps([pre_else_cl, after_else_cl])
                    if else_falls
                    else pre_else_cl
                )
            elif isinstance(stmt, ast.While):
                check_expr(stmt.test, cur, cur_closures)
                after_body, body_falls, after_body_cl = check_stmts(stmt.body, set(cur), dict(cur_closures))
                pre_else_live = set(cur) | (after_body if body_falls else set())
                pre_else_cl = (
                    _merge_closure_maps([cur_closures, after_body_cl])
                    if body_falls
                    else dict(cur_closures)
                )
                after_else, else_falls, after_else_cl = check_stmts(stmt.orelse, pre_else_live, pre_else_cl)
                cur = pre_else_live | (after_else if else_falls else set())
                cur_closures = (
                    _merge_closure_maps([pre_else_cl, after_else_cl])
                    if else_falls
                    else pre_else_cl
                )
            elif isinstance(stmt, (ast.With, ast.AsyncWith)):
                for item in stmt.items:
                    check_expr(item.context_expr, cur, cur_closures)
                    if item.optional_vars is not None:
                        check_target_loads(item.optional_vars, cur, cur_closures)
                        bound = _extract_bound_names(item.optional_vars)
                        cur -= bound
                        for name in bound:
                            cur_closures.pop(name, None)
                cur, falls, cur_closures = check_stmts(stmt.body, cur, cur_closures)
                if not falls:
                    return set(), False, cur_closures
            elif isinstance(stmt, ast.Try) or (hasattr(ast, "TryStar") and isinstance(stmt, ast.TryStar)):
                body_live, body_falls, body_cl = check_stmts(stmt.body, set(cur), dict(cur_closures))
                continuing_lives = []
                continuing_cls = []
                for handler in stmt.handlers:
                    h_live = set(cur) | (body_live if body_falls else set())
                    h_cl = (
                        _merge_closure_maps([cur_closures, body_cl])
                        if body_falls
                        else dict(cur_closures)
                    )
                    check_expr(handler.type, h_live, h_cl)
                    if handler.name:
                        h_live.discard(handler.name)
                        h_cl.pop(handler.name, None)
                    h_out, h_falls, h_out_cl = check_stmts(handler.body, h_live, h_cl)
                    if h_falls:
                        continuing_lives.append(h_out)
                        continuing_cls.append(h_out_cl)
                if body_falls:
                    if stmt.orelse:
                        else_out, else_falls, else_out_cl = check_stmts(
                            stmt.orelse, set(body_live), dict(body_cl)
                        )
                        if else_falls:
                            continuing_lives.append(else_out)
                            continuing_cls.append(else_out_cl)
                    else:
                        continuing_lives.append(body_live)
                        continuing_cls.append(body_cl)
                if stmt.finalbody:
                    if continuing_lives:
                        merged_live = set().union(*continuing_lives)
                        merged_cl = _merge_closure_maps(continuing_cls)
                        cur, falls, cur_closures = check_stmts(stmt.finalbody, merged_live, merged_cl)
                        if not falls:
                            return set(), False, cur_closures
                    else:
                        # All try/except/else paths terminated; still inspect finally for reads.
                        final_in = set(cur) | (body_live if body_falls else set())
                        check_stmts(stmt.finalbody, final_in, dict(cur_closures))
                        return set(), False, cur_closures
                else:
                    if not continuing_lives:
                        return set(), False, cur_closures
                    cur = set().union(*continuing_lives)
                    cur_closures = _merge_closure_maps(continuing_cls)
            elif hasattr(ast, "Match") and isinstance(stmt, ast.Match):
                check_expr(stmt.subject, cur, cur_closures)
                continuing_lives = []
                continuing_cls = []
                has_irrefutable = False
                for case in stmt.cases:
                    pat_names = _extract_pattern_names(case.pattern)
                    c_live = set(cur) - pat_names
                    c_cl = {k: v for k, v in cur_closures.items() if k not in pat_names}
                    check_expr(case.guard, c_live, c_cl)
                    c_out, c_falls, c_out_cl = check_stmts(case.body, c_live, c_cl)
                    if c_falls:
                        continuing_lives.append(c_out)
                        continuing_cls.append(c_out_cl)
                    if case.guard is None and _is_irrefutable_pattern(case.pattern):
                        has_irrefutable = True
                        break
                if not has_irrefutable:
                    continuing_lives.append(set(cur))
                    continuing_cls.append(dict(cur_closures))
                if not continuing_lives:
                    return set(), False, cur_closures
                cur = set().union(*continuing_lives)
                cur_closures = _merge_closure_maps(continuing_cls)
            else:
                for child in ast.iter_child_nodes(stmt):
                    check_expr(child, cur, cur_closures)
        return cur, True, cur_closures

    out_live, falls_through, _ = check_stmts(
        body, set(tracked_params), dict(initial_closures or {})
    )
    return found, out_live, falls_through, return_lives


def _forward_reads_live_param(body: list[ast.stmt], extra_params: set[str]) -> bool:
    """Return True iff `body` may read any original parameter in `extra_params`."""
    read_any, _, _, _ = _analyze_body_param_flow(body, set(extra_params))
    return read_any


def _find_invalid_forward_methods(tree: ast.Module) -> list[str]:
    """Rule 22: detect empty, identity, or parameter-ignoring forward() methods."""
    issues: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name != "forward":
            continue
        args = node.args
        all_pos = list(args.posonlyargs) + list(args.args)
        if not all_pos or all_pos[0].arg != "self":
            continue
        extra_params = (
            [a.arg for a in all_pos[1:]]
            + [a.arg for a in args.kwonlyargs]
            + ([args.vararg.arg] if args.vararg else [])
            + ([args.kwarg.arg] if args.kwarg else [])
        )
        if not extra_params:
            continue

        body = list(node.body)
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            body = body[1:]

        if not body or all(
            isinstance(stmt, ast.Pass)
            or (
                isinstance(stmt, ast.Expr)
                and isinstance(stmt.value, ast.Constant)
                and stmt.value.value is Ellipsis
            )
            for stmt in body
        ):
            issues.append(f"line {node.lineno}: empty/pass forward()")
            continue

        if (
            len(body) == 1
            and isinstance(body[0], ast.Return)
            and isinstance(body[0].value, ast.Name)
            and body[0].value.id in extra_params
        ):
            issues.append(
                f"line {node.lineno}: identity forward() returning {body[0].value.id!r}"
            )
            continue

        if not _forward_reads_live_param(body, set(extra_params)):
            issues.append(
                f"line {node.lineno}: forward() does not reference input parameters "
                f"({', '.join(extra_params)})"
            )
    return issues


def _iter_inspectable_strings(obj: object) -> list[str]:
    """Collect text strings from nested JSON structures, skipping binary media payloads.

    Contiguous string items inside lists (e.g. multi-line `outputs[].text` or
    `image/svg+xml` line arrays) are also joined so path fragments split across
    list entries (`["/tm", "p/file.csv"]`) are still inspected intact.
    """
    out: list[str] = []
    stack: list[object] = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, str):
            out.append(cur)
        elif isinstance(cur, list):
            str_run: list[str] = []
            for item in cur:
                if isinstance(item, str):
                    str_run.append(item)
                else:
                    if len(str_run) > 1:
                        out.append("".join(str_run))
                        out.append("\n".join(str_run))
                    str_run = []
            if len(str_run) > 1:
                out.append("".join(str_run))
                out.append("\n".join(str_run))
            stack.extend(reversed(cur))
        elif isinstance(cur, dict):
            for k, v in reversed(list(cur.items())):
                if isinstance(k, str):
                    out.append(k)
                if k in BINARY_DATA_KEYS:
                    continue
                stack.append(v)
    return out


def _check_sensitive_paths(path: Path, location: str, text: str) -> list[str]:
    """Detect temporary session paths, legacy workdirs, /tmp/, and /Users/ or /home/ leaks."""
    errors: list[str] = []
    normalized = unicodedata.normalize("NFC", text)
    if TEMP_SESSION_PATH in normalized or LEGACY_WORKDIR in normalized:
        errors.append(f"{path}: {location}: contains temporary generation path")
    scrubbed = URL_SPAN_RE.sub(" ", normalized).replace("file://", " ")
    tmp_match = ABS_TMP_PATH_RE.search(scrubbed)
    if tmp_match:
        errors.append(
            f"{path}: {location}: contains non-portable temporary path "
            f"({tmp_match.group(0)!r})"
        )
    home_match = ABS_USER_HOME_PATH_RE.search(scrubbed)
    if home_match:
        errors.append(
            f"{path}: {location}: contains non-portable user home path "
            f"({home_match.group(0)!r})"
        )
    return errors


def _find_glued_comment_after_word(text: str) -> str | None:
    """Rule 13: detect `# Comment` glued to an identifier or earlier comment.

    Inspects Python `COMMENT` tokens from the prepared source so `#` inside
    string literals (e.g. URL fragments like `https://example.com/docs#Overview`)
    never triggers false positives, while detecting both `word# Comment` and
    glued `# comment 1# comment 2` inside a single comment token.
    """
    prepared = _prepare_python_source(text)
    if prepared is None:
        return None
    try:
        for tok in tokenize.generate_tokens(io.StringIO(prepared).readline):
            if tok.type == tokenize.COMMENT:
                before = tok.line[: tok.start[1]]
                if TRAILING_LOWER_WORD_RE.search(before) and COMMENT_STARTS_UPPER_RE.match(tok.string):
                    return tok.line.strip()
                inner_scrubbed = URL_SPAN_RE.sub(" ", tok.string[1:])
                if INNER_COMMENT_GLUED_HASH_RE.search(inner_scrubbed):
                    return tok.line.strip()
        return None
    except (tokenize.TokenError, IndentationError, UnicodeEncodeError, ValueError):
        for code_line in prepared.splitlines():
            scrubbed = URL_SPAN_RE.sub(" ", code_line)
            if GLUED_COMMENT_AFTER_WORD_RE.search(scrubbed):
                return code_line.strip()
        return None


def validate_notebook(
    path: Path,
    notebook_names: set[str],
    notebook_paths: set[Path] | None = None,
) -> list[str]:
    errors: list[str] = []

    try:
        nb = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover - error string is the behavior
        return [f"{path}: invalid JSON: {exc}"]

    if not isinstance(nb, dict):
        return [f"{path}: notebook root must be a JSON object"]

    cells = nb.get("cells")
    if not isinstance(cells, list):
        return [f"{path}: notebook 'cells' must be a list"]
    if not cells:
        errors.append(f"{path}: notebook has no cells")
        return errors

    raw_metadata = nb.get("metadata")
    if raw_metadata is None:
        metadata: dict = {}
    elif isinstance(raw_metadata, dict):
        metadata = raw_metadata
    else:
        errors.append(f"{path}: notebook 'metadata' must be an object")
        metadata = {}

    if not metadata.get("kernelspec"):
        errors.append(f"{path}: missing kernelspec metadata")

    for meta_str in _iter_inspectable_strings(metadata):
        errors.extend(_check_sensitive_paths(path, "notebook metadata", meta_str))

    first_cell = cells[0]
    if not isinstance(first_cell, dict):
        errors.append(f"{path}: first cell must be the standardized notebook header")
    else:
        first_text = source_text(first_cell)
        if first_cell.get("cell_type") != "markdown" or HEADER_MARKER not in first_text:
            errors.append(f"{path}: first cell must be the standardized notebook header")

    if len(cells) < 2:
        errors.append(f"{path}: notebook has only a header cell and no body")
    if not any(isinstance(c, dict) and c.get("cell_type") == "code" for c in cells):
        errors.append(f"{path}: notebook has no code cells")

    if not metadata.get("course_title") or not metadata.get("course_description"):
        errors.append(f"{path}: missing course title/description metadata")

    nbformat_major = nb.get("nbformat", 4)
    nbformat_minor = nb.get("nbformat_minor", 0)
    if not _is_int(nbformat_major) or not _is_int(nbformat_minor):
        errors.append(
            f"{path}: invalid nbformat version ({nbformat_major!r}.{nbformat_minor!r}; expected integers)"
        )

    def _coerce_ver(v: object) -> int | None:
        if _is_int(v):
            return v  # type: ignore[return-value]
        if isinstance(v, str):
            s = v.strip()
            if s.isascii() and s.isdigit():
                return int(s)
        return None

    major_num = _coerce_ver(nbformat_major)
    minor_num = _coerce_ver(nbformat_minor)
    requires_cell_ids = (
        major_num is not None
        and minor_num is not None
        and major_num >= 4
        and minor_num >= 5
    )

    seen_cell_ids: set[str] = set()
    previous_markdown_norm: str | None = None
    for cell_index, cell in enumerate(cells, start=1):
        if not isinstance(cell, dict):
            errors.append(f"{path}: cell {cell_index}: cell must be a JSON object")
            previous_markdown_norm = None
            continue

        raw_source = cell.get("source")
        if not (
            isinstance(raw_source, str)
            or (isinstance(raw_source, list) and all(isinstance(part, str) for part in raw_source))
        ):
            errors.append(
                f"{path}: cell {cell_index}: invalid cell 'source' (must be a string or list of strings)"
            )
        text = source_text(cell)
        if SURROGATE_RE.search(text):
            errors.append(
                f"{path}: cell {cell_index}: source contains invalid Unicode surrogate character"
            )
        cell_type = cell.get("cell_type")
        if not isinstance(cell_type, str) or cell_type not in VALID_CELL_TYPES:
            errors.append(
                f"{path}: cell {cell_index}: invalid cell_type {cell_type!r} "
                f"(expected one of {', '.join(sorted(VALID_CELL_TYPES))})"
            )

        if LEGACY_PLACEHOLDER in text:
            errors.append(
                f"{path}: cell {cell_index}: use 'TAREFA DO ALUNO' instead of the legacy placeholder"
            )
        # Rule 15: detect residual corruption where 'TAREFA DO ALUNO' leaked
        # into prose or code strings (glued letters, pluralized, or replacing
        # Portuguese 'todo'/'metodo').
        tarefa_leak = TAREFA_GLUED_OR_PLURAL_RE.search(text) or TAREFA_PROSE_LEAK_RE.search(text)
        if tarefa_leak:
            errors.append(
                f"{path}: cell {cell_index}: residual 'TAREFA DO ALUNO' text "
                f"corruption detected ({tarefa_leak.group(0)!r})"
            )
        errors.extend(_check_sensitive_paths(path, f"cell {cell_index}", text))
        cell_meta = cell.get("metadata")
        if cell_meta is not None and not isinstance(cell_meta, dict):
            errors.append(f"{path}: cell {cell_index}: metadata must be an object")
        else:
            for meta_str in _iter_inspectable_strings(cell_meta):
                errors.extend(_check_sensitive_paths(path, f"cell {cell_index} metadata", meta_str))

        text_without_urls = URL_SPAN_RE.sub(" ", text)
        for match in NOTEBOOK_REF_RE.finditer(text_without_urls):
            ref = match.group(1)
            if "/" in ref:
                if notebook_paths is not None:
                    found_ref = (path.parent / ref).resolve() in notebook_paths
                else:
                    found_ref = (path.parent / ref).is_file()
                if not found_ref:
                    errors.append(
                        f"{path}: cell {cell_index}: references missing notebook {ref}"
                    )
            elif ref not in notebook_names:
                errors.append(
                    f"{path}: cell {cell_index}: references missing notebook {ref}"
                )

        # Rule 6: every cell must carry a valid, unique id (1..64 chars) in nbformat 4.5+.
        if requires_cell_ids:
            cell_id = cell.get("id")
            if not isinstance(cell_id, str) or not CELL_ID_RE.fullmatch(cell_id):
                errors.append(
                    f"{path}: cell {cell_index}: invalid cell id {cell_id!r} "
                    f"(must match ^[a-zA-Z0-9_-]{{1,64}}\\Z)"
                )
            elif cell_id in seen_cell_ids:
                errors.append(
                    f"{path}: cell {cell_index}: duplicate cell id {cell_id!r}"
                )
            else:
                seen_cell_ids.add(cell_id)

        # Rule 16: nbformat 4.5 forbids code-only keys on non-code cells.
        if cell_type != "code":
            forbidden_keys = [k for k in ("execution_count", "outputs") if k in cell]
            if forbidden_keys:
                errors.append(
                    f"{path}: cell {cell_index}: {cell_type} cell must not carry "
                    f"code-only keys ({', '.join(forbidden_keys)})"
                )

        # Rule 1: consecutive duplicate markdown cells.
        if cell_type == "markdown":
            normalized = text.strip()
            if normalized and previous_markdown_norm == normalized:
                errors.append(
                    f"{path}: cell {cell_index}: consecutive duplicate markdown cell"
                )
            previous_markdown_norm = normalized

            # Rule 7: markdown cell that is actually Python code (should be a
            # code cell, or wrapped in a triple-backtick fence).
            if _md_looks_like_python(text):
                errors.append(
                    f"{path}: cell {cell_index}: markdown cell contains raw Python "
                    f"code without a fence (should be a code cell)"
                )

            # Strip CommonMark fences (``` and ~~~) once before checking heading/bullet rules.
            text_no_fences = _strip_markdown_fences(text)

            # Rule 17: markdown cell containing a raw Python exercise scaffold
            # outside CommonMark code fences and inline code spans.
            if _md_has_raw_exercise_scaffold(text):
                errors.append(
                    f"{path}: cell {cell_index}: markdown cell contains raw Python "
                    f"exercise scaffold outside a code fence (should be a code cell)"
                )

            # Rule 8: heading marker glued to non-heading content on the
            # same line — fingerprint of the newline-stripping corruption.
            if COLLAPSED_HEADING_RE.search(text_no_fences):
                errors.append(
                    f"{path}: cell {cell_index}: heading is glued to content on "
                    f"the same line (markdown line breaks were stripped)"
                )

            # Rule 9: fenced code block opener glued to code on same line, or
            # any fence whose inner body has comments concatenated without
            # newlines (`text# next-comment`). Multi-line fences with clean
            # comment-per-line layout are not flagged.
            for fm in FENCE_OPEN_RE.finditer(text):
                first_line = fm.group(1)
                if _first_line_has_glued_lang(first_line):
                    errors.append(
                        f"{path}: cell {cell_index}: fenced code block opener "
                        f"is glued to code on the same line "
                        f"(```{first_line[:30]}...)"
                    )
                    break
                if GLUED_COMMENT_RE.search(first_line):
                    errors.append(
                        f"{path}: cell {cell_index}: fenced code block has "
                        f"multiple `#` comments glued without newlines"
                    )
                    break

            # Rule 10: fence INNER body has residual corruption fingerprints.
            # Scans the body line by line. Inner identifiers with underscores
            # are common in legit Python (`read_csv`, `query_vec`), so the
            # word-glued-to-underscore-identifier check is only applied to
            # lines that START with `#` (Python comments) — where the
            # corruption shows up as a comment glued to a code statement.
            for fbm in FENCE_BODY_RE.finditer(text):
                body = fbm.group(2)
                for body_line in body.split("\n"):
                    if GLUED_COMMENT_RE.search(body_line):
                        errors.append(
                            f"{path}: cell {cell_index}: fenced code block "
                            f"has comments glued without a newline "
                            f"(`{body_line[:60]}`)"
                        )
                        break
                    if CLOSER_GLUED_UPPER_RE.search(body_line):
                        errors.append(
                            f"{path}: cell {cell_index}: fenced code block "
                            f"has `)X_identifier` glued statement boundary "
                            f"(`{body_line[:60]}`)"
                        )
                        break
                    is_comment_line = body_line.lstrip().startswith("#")
                    if is_comment_line and WORD_GLUED_UNDERSCORE_ID_RE.search(body_line):
                        errors.append(
                            f"{path}: cell {cell_index}: fenced code block "
                            f"has comment word glued to underscore identifier "
                            f"(`{body_line[:60]}`)"
                        )
                        break
                    if is_comment_line and WORD_GLUED_LOWER_ASSIGN_RE.search(body_line):
                        errors.append(
                            f"{path}: cell {cell_index}: fenced code block "
                            f"has ambiguous word-glued-to-variable boundary "
                            f"that needs manual fix (`{body_line[:60]}`)"
                        )
                        break
                    if is_comment_line and LOWER_UPPER_OPERATOR_RE.search(body_line):
                        errors.append(
                            f"{path}: cell {cell_index}: fenced code block "
                            f"has lowercase-Upper boundary glued to operator "
                            f"(`{body_line[:60]}`)"
                        )
                        break
                    if WORD_GLUED_KEYWORD_RE.search(body_line):
                        errors.append(
                            f"{path}: cell {cell_index}: fenced code block "
                            f"has word glued to Python keyword "
                            f"(`{body_line[:60]}`)"
                        )
                        break
                else:
                    continue
                break

            # Rule 11: bullet item glued to prior content OUTSIDE a fence
            # (`BPTT)- **5A_1**`, `dados?- [ ] checkbox`). Math like
            # `F(5) - F(2)` (with whitespace around the dash) is not flagged.
            if BULLET_GLUED_RE.search(text_no_fences):
                match = BULLET_GLUED_RE.search(text_no_fences)
                start = max(0, match.start() - 30)
                end = min(len(text_no_fences), match.end() + 30)
                errors.append(
                    f"{path}: cell {cell_index}: bullet item glued to prior "
                    f"content (`{text_no_fences[start:end]!r}`)"
                )
        else:
            previous_markdown_norm = None

        # Rule 4: generic scaffolding placeholders.
        # Exercise-tagged cells are deliberately scaffolded for students
        # (e.g. `None  # sua resposta aqui`), so we skip them to avoid noise.
        cell_tags = _cell_tags(cell)
        if isinstance(cell_meta, dict) and "tags" in cell_meta:
            raw_tags = cell_meta.get("tags")
            if not isinstance(raw_tags, list):
                errors.append(f"{path}: cell {cell_index}: metadata.tags must be a list")
            else:
                for raw_tag in raw_tags:
                    if not isinstance(raw_tag, str) or not raw_tag.strip():
                        errors.append(
                            f"{path}: cell {cell_index}: invalid empty or non-string tag {raw_tag!r}"
                        )
        for forbidden_tag in sorted(FORBIDDEN_CELL_TAGS & set(cell_tags)):
            errors.append(
                f"{path}: cell {cell_index}: forbidden tag {forbidden_tag!r} is not allowed"
            )
        # Rule 19: enforce strict separation between 'exercise' and 'solution'
        # cells — never allow both tags on the same cell, and never allow
        # 'TAREFA DO ALUNO' in code cells that are not tagged 'exercise'.
        if "exercise" in cell_tags and "solution" in cell_tags:
            errors.append(
                f"{path}: cell {cell_index}: cell must not carry both 'exercise' and "
                f"'solution' tags (split into separate exercise scaffold and solution cells)"
            )
        if cell_type == "code" and "TAREFA DO ALUNO" in text and "exercise" not in cell_tags:
            errors.append(
                f"{path}: cell {cell_index}: code cell with 'TAREFA DO ALUNO' must be "
                f"tagged 'exercise' (and never 'solution')"
            )
        # Rule 23: 'solution' tag must never be applied to non-code cells (markdown or raw).
        if cell_type != "code" and "solution" in cell_tags:
            errors.append(
                f"{path}: cell {cell_index}: {cell_type} cell must not carry 'solution' tag"
            )
        if "exercise" not in cell_tags and _has_generic_placeholder(cell_type or "", text):
            errors.append(
                f"{path}: cell {cell_index}: contains generic placeholder text"
            )

        if cell_type != "code":
            continue

        # Rule 6: outputs are allowed (didactic render), but with two guards:
        # (a) never commit an error output — that means a cell was committed
        #     in a broken state;
        # (b) never commit any output for an `exercise`-only scaffold — those
        #     cells are stubs for the student to fill in.
        raw_outputs = cell.get("outputs")
        if raw_outputs is None:
            outputs: list = []
        elif isinstance(raw_outputs, list):
            outputs = raw_outputs
        else:
            errors.append(f"{path}: cell {cell_index}: code cell 'outputs' must be a list")
            outputs = []
        for out_str in _iter_inspectable_strings(outputs):
            errors.extend(_check_sensitive_paths(path, f"cell {cell_index} outputs", out_str))
        for output in outputs:
            if isinstance(output, dict) and output.get("output_type") == "error":
                ename = output.get("ename", "error")
                errors.append(
                    f"{path}: cell {cell_index}: committed output contains error ({ename})"
                )
                break
        if outputs and "exercise" in cell_tags and "solution" not in cell_tags:
            errors.append(
                f"{path}: cell {cell_index}: exercise-only scaffold must not carry outputs"
            )

        # Rule 2: code cell that is entirely a comment block (likely broken).
        if _is_comment_only_code(text):
            errors.append(
                f"{path}: cell {cell_index}: code cell appears to contain only comments "
                f"(possible broken code)"
            )

        # Rule 12: code cell collapsed into a single giant comment line
        # (newline-stripping corruption; executes as a silent no-op).
        if _is_collapsed_code(text):
            errors.append(
                f"{path}: cell {cell_index}: code cell collapsed into a single "
                f"comment line (newline-stripping corruption)"
            )

        # Rule 13: glued statement boundaries inside code lines.
        for code_line in text.splitlines():
            if GLUED_STMT_PRINT_RE.search(code_line):
                errors.append(
                    f"{path}: cell {cell_index}: code line has `)print(` glued "
                    f"statement boundary (`{code_line.strip()[:60]}`)"
                )
                break
        glued_comment = _find_glued_comment_after_word(text)
        if glued_comment:
            errors.append(
                f"{path}: cell {cell_index}: code line has comment glued "
                f"after word (`{glued_comment[:60]}`)"
            )

        # Rule 3: solution cell that is a stub.
        if _is_stub_solution(cell, text):
            errors.append(
                f"{path}: cell {cell_index}: solution cell appears to be empty/stub"
            )

        if "exercise" not in cell_tags:
            # Rule 20(a): placeholder comment mentioning `removed`.
            removed_comment = _find_removed_comment(text)
            if removed_comment:
                errors.append(
                    f"{path}: cell {cell_index}: code cell contains 'removed' "
                    f"placeholder comment (`{removed_comment[:60]}`)"
                )

            # Rule 21: commented-out plotting or statistical distribution calls.
            commented_call = _find_commented_plot_or_stats(text)
            if commented_call:
                errors.append(
                    f"{path}: cell {cell_index}: code cell contains commented-out "
                    f"plot or statistical calculation (`{commented_call[:60]}`)"
                )

        tree: ast.Module | None = None
        prepared = _prepare_python_source(text)
        if prepared is not None:
            try:
                tree = ast.parse(prepared)
            except SyntaxError as exc:
                errors.append(
                    f"{path}: cell {cell_index}: Python syntax error at line "
                    f"{exc.lineno}: {exc.msg}"
                )
            except (UnicodeEncodeError, ValueError) as exc:
                errors.append(
                    f"{path}: cell {cell_index}: invalid Python source encoding: {exc}"
                )

        if tree is not None and "exercise" not in cell_tags:
            # Rule 20(b): code cell whose AST body is only literal-constant print() calls.
            if _is_constant_print_only(tree):
                errors.append(
                    f"{path}: cell {cell_index}: code cell contains only constant "
                    f"print() statements (convert to markdown or implement code)"
                )
            # Rule 22: empty, identity, or parameter-ignoring forward() method.
            for reason in _find_invalid_forward_methods(tree):
                errors.append(
                    f"{path}: cell {cell_index}: invalid forward() method ({reason})"
                )

    # Rule 5: exercise-solution completeness.
    errors.extend(_check_exercise_solution_completeness(path, cells))

    # Rule 14: committed execution_counts form one clean top-to-bottom run.
    errors.extend(_check_execution_hygiene(path, cells))

    return [_sanitize_diagnostic_text(err) for err in errors]


CATALOG_NAME = "catalogo.json"
CATALOG_TOP_KEYS = {"versao", "modulos", "notebooks"}
CATALOG_MODULE_KEYS = {"id", "titulo", "pasta"}
CATALOG_MODULE_OPTIONAL_KEYS = {"modulo_pai"}
CATALOG_NOTEBOOK_KEYS = {
    "arquivo",
    "modulo",
    "tempo_estimado_horas",
    "tempo_origem",
    "pre_requisitos",
    "pre_requisitos_origem",
}
CATALOG_MODULE_ID_RE = re.compile(r"^0[0-9][A-Z]?$")
CATALOG_TEMPO_ORIGENS = {"notebook", "estimativa"}
CATALOG_PRE_ORIGENS = {"notebook", "conexoes", "trilha", "sequencia"}
CATALOG_TEMPO_MAX_HORAS = 40
CATALOG_HEADER_CELLS = 8
# Tempo declarado no cabeçalho, nas grafias em uso: "**Tempo estimado:** 3–4 horas",
# "**Tempo estimado**: 10-12h", "**Tempo**: 12-14h", "**Tempo de Estudo:** 8-10 horas", "**Tempo estimado:** 12 horas".
HEADER_TEMPO_RE = re.compile(
    r"(?i)\*\*tempo(?: estimado| de estudo)?(?::\*\*|\*\*\s*:)\s*(\d+)\s*(?:[\u2013-]\s*(\d+))?\s*(?:h\b|horas)"
)


def declared_tempo(path: Path) -> list[int] | None:
    """Faixa de horas declarada no cabeçalho do notebook (primeiras células markdown), ou None."""
    try:
        nb = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(nb, dict):
        return None
    raw_cells = nb.get("cells")
    if not isinstance(raw_cells, list):
        return None
    cells = raw_cells[:CATALOG_HEADER_CELLS]
    head = "\n".join(
        source_text(c)
        for c in cells
        if isinstance(c, dict) and c.get("cell_type") == "markdown"
    )
    match = HEADER_TEMPO_RE.search(head)
    if not match:
        return None
    low = int(match.group(1))
    return [low, int(match.group(2) or low)]


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_notebook_subdir(folder: object) -> bool:
    """Pasta de módulo: caminho normalizado `notebooks/<...>`, sem `.`/`..`, que existe e fica dentro de notebooks/."""
    if not isinstance(folder, str):
        return False
    parts = folder.split("/")
    if len(parts) < 2 or parts[0] != "notebooks" or any(p in ("", ".", "..") for p in parts[1:]):
        return False
    path = ROOT / folder
    if not path.is_dir():
        return False
    try:
        path.resolve().relative_to((ROOT / "notebooks").resolve())
    except ValueError:  # link simbólico que sai de notebooks/
        return False
    return True


def validate_catalog(notebooks: list[Path]) -> list[str]:
    """Confere notebooks/catalogo.json contra os arquivos e os cabeçalhos dos notebooks.

    A ordem da lista `notebooks` é a ordem de estudo (anterior/próximo). Cada pré-requisito
    aponta para um notebook (pelo nome do arquivo sem extensão) ou um módulo inteiro que vem antes.
    """
    path = NOTEBOOK_ROOT / CATALOG_NAME
    where = f"notebooks/{CATALOG_NAME}"
    if not path.is_file():
        return [f"{where}: catalog not found; every notebook must be listed there"]
    try:
        catalog = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # pragma: no cover - error string is the behavior
        return [f"{where}: invalid JSON: {exc}"]
    if not isinstance(catalog, dict) or set(catalog) != CATALOG_TOP_KEYS:
        return [f"{where}: top-level keys must be exactly {sorted(CATALOG_TOP_KEYS)}"]
    errors: list[str] = []
    if catalog["versao"] != 1 or not _is_int(catalog["versao"]):
        errors.append(f"{where}: versao must be 1")

    modules = catalog["modulos"]
    if not isinstance(modules, list) or not modules:
        return errors + [f"{where}: modulos must be a non-empty list"]
    module_order: dict[str, int] = {}
    module_dirs: dict[str, str] = {}
    for index, module in enumerate(modules):
        label = f"{where}: modulos[{index}]"
        if not isinstance(module, dict):
            errors.append(f"{label}: must be an object")
            continue
        keys = set(module)
        if not CATALOG_MODULE_KEYS <= keys or keys - CATALOG_MODULE_KEYS - CATALOG_MODULE_OPTIONAL_KEYS:
            errors.append(f"{label}: keys must be {sorted(CATALOG_MODULE_KEYS)} plus optional modulo_pai")
            continue
        module_id = module["id"]
        if not isinstance(module_id, str) or not CATALOG_MODULE_ID_RE.match(module_id):
            errors.append(f"{label}: invalid module id {module_id!r}")
            continue
        if module_id in module_order:
            errors.append(f"{label}: duplicate module id {module_id}")
            continue
        if not isinstance(module["titulo"], str) or not module["titulo"].strip():
            errors.append(f"{label}: titulo must be a non-empty string")
        folder = module["pasta"]
        if not _is_notebook_subdir(folder):
            errors.append(f"{label}: pasta {folder!r} is not a directory under notebooks/")
        parent = module.get("modulo_pai")
        if parent is not None and (not isinstance(parent, str) or parent not in module_order):
            errors.append(f"{label}: modulo_pai {parent!r} must be a module listed before it")
        module_order[module_id] = index
        module_dirs[module_id] = folder if isinstance(folder, str) else ""

    entries = catalog["notebooks"]
    if not isinstance(entries, list):
        return errors + [f"{where}: notebooks must be a list"]

    expected = {p.relative_to(ROOT).as_posix(): p for p in notebooks}
    seen: dict[str, int] = {}
    stems_before: set[str] = set()
    module_last_seen: dict[str, int] = {}
    last_module_rank = -1
    valid_entries: list[tuple[int, dict]] = []
    for index, entry in enumerate(entries):
        label = f"{where}: notebooks[{index}]"
        if not isinstance(entry, dict) or set(entry) != CATALOG_NOTEBOOK_KEYS:
            errors.append(f"{label}: keys must be exactly {sorted(CATALOG_NOTEBOOK_KEYS)}")
            continue
        rel = entry["arquivo"]
        if not isinstance(rel, str) or rel not in expected:
            errors.append(f"{label}: arquivo {rel!r} is not a notebook of the repository")
            continue
        if rel in seen:
            errors.append(f"{label}: arquivo {rel} listed twice")
            continue
        seen[rel] = index
        label = f"{where}: {rel}"
        module_id = entry["modulo"]
        if not isinstance(module_id, str) or module_id not in module_order:
            errors.append(f"{label}: unknown modulo {module_id!r}")
        else:
            if Path(rel).parent.as_posix() != module_dirs[module_id]:
                errors.append(f"{label}: modulo {module_id} has pasta {module_dirs[module_id]}, not the notebook folder")
            rank = module_order[module_id]
            if rank < last_module_rank:
                errors.append(f"{label}: modulo {module_id} out of order (notebooks follow the order of modulos)")
            last_module_rank = max(last_module_rank, rank)
        valid_entries.append((index, entry))

    missing = sorted(set(expected) - set(seen))
    for rel in missing:
        errors.append(f"{where}: notebook {rel} is missing from the catalog")

    # Último índice de cada módulo (um submódulo também conta para o módulo pai).
    parents = {
        m["id"]: m.get("modulo_pai")
        for m in modules
        if isinstance(m, dict) and isinstance(m.get("id"), str) and isinstance(m.get("modulo_pai"), str)
    }
    for index, entry in valid_entries:
        module_id = entry["modulo"] if isinstance(entry["modulo"], str) else None
        visited: set[str] = set()
        while module_id and module_id not in visited:  # modulo_pai inválido (ciclo) já foi reportado acima
            visited.add(module_id)
            module_last_seen[module_id] = index
            module_id = parents.get(module_id)

    for index, entry in valid_entries:
        rel = entry["arquivo"]
        label = f"{where}: {rel}"
        stem = Path(rel).stem

        tempo = entry["tempo_estimado_horas"]
        tempo_ok = (
            isinstance(tempo, list)
            and len(tempo) == 2
            and all(_is_int(v) for v in tempo)
            and 1 <= tempo[0] <= tempo[1] <= CATALOG_TEMPO_MAX_HORAS
        )
        if not tempo_ok:
            errors.append(f"{label}: tempo_estimado_horas must be [min, max] integers with 1 <= min <= max <= {CATALOG_TEMPO_MAX_HORAS}")
        origem = entry["tempo_origem"]
        if not isinstance(origem, str) or origem not in CATALOG_TEMPO_ORIGENS:
            errors.append(f"{label}: tempo_origem must be one of {sorted(CATALOG_TEMPO_ORIGENS)}")
        else:
            declared = declared_tempo(expected[rel])
            if declared is not None and origem != "notebook":
                errors.append(f"{label}: the notebook header declares {declared[0]}-{declared[1]} h, so tempo_origem must be notebook")
            elif declared is None and origem == "notebook":
                errors.append(f"{label}: tempo_origem is notebook but the header declares no time")
            elif declared is not None and tempo_ok and tempo != declared:
                errors.append(f"{label}: tempo_estimado_horas {tempo} differs from the header ({declared[0]}-{declared[1]} h)")

        pre_origem = entry["pre_requisitos_origem"]
        if not isinstance(pre_origem, str) or pre_origem not in CATALOG_PRE_ORIGENS:
            errors.append(f"{label}: pre_requisitos_origem must be one of {sorted(CATALOG_PRE_ORIGENS)}")
        prereqs = entry["pre_requisitos"]
        if not isinstance(prereqs, list) or not all(isinstance(p, str) for p in prereqs):
            errors.append(f"{label}: pre_requisitos must be a list of strings")
        else:
            if len(set(prereqs)) != len(prereqs):
                errors.append(f"{label}: duplicate pre_requisitos")
            for prereq in prereqs:
                if prereq == stem:
                    errors.append(f"{label}: lists itself as pre-requisite")
                elif prereq in module_order:
                    last = module_last_seen.get(prereq)
                    if last is None or last >= index:
                        errors.append(f"{label}: pre-requisite module {prereq} must be entirely before this notebook")
                elif prereq not in stems_before:
                    errors.append(f"{label}: pre-requisite {prereq!r} is not a notebook listed before this one")
        stems_before.add(stem)

    return errors


README_NOTEBOOK_TOTAL_RE = re.compile(r"\*\*Notebooks:\*\*\s*(\d+)")
README_CELL_TOTAL_RE = re.compile(
    r"\*\*C[ée]lulas:\*\*\s*(\d+)\s*\((\d+)\s*markdown,\s*(\d+)\s*c[óo]digo\)"
)
README_MODULE_ROW_RE = re.compile(
    r"\|\s*\d+[A-Z]?\s*-[^|]+\|\s*`(notebooks/[^`]+)`\s*\|\s*(\d+)\s*\|"
)


def _normalize_ref_label(label: str) -> str:
    """Normalize a Markdown link reference label per CommonMark §4.7 / §6.6."""
    return " ".join(label.strip().split()).casefold()


def _parse_dest_and_optional_title(
    text: str,
    pos: int,
    *,
    require_closing_paren: bool,
) -> tuple[str, int] | None:
    """Parse `<dest>` or `dest` plus optional `"..."`/`'...'`/`(...)` title."""
    n = len(text)
    i = pos
    while i < n and text[i] in " \t":
        i += 1
    if i >= n:
        return None
    if text[i] == "<":
        end_angle = text.find(">", i + 1)
        if end_angle == -1 or "\n" in text[i + 1 : end_angle]:
            return None
        dest = text[i + 1 : end_angle]
        i = end_angle + 1
    else:
        dest_start = i
        paren_depth = 0
        while i < n:
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch in " \t\r\n":
                break
            if ch == "(":
                paren_depth += 1
            elif ch == ")":
                if require_closing_paren and paren_depth == 0:
                    break
                paren_depth = max(0, paren_depth - 1)
            i += 1
        dest = text[dest_start:i]
        if not dest:
            return None
    while i < n and text[i] in " \t":
        i += 1
    if i < n and text[i] in ('"', "'", "("):
        quote = text[i]
        close_ch = ")" if quote == "(" else quote
        i += 1
        while i < n:
            ch = text[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == close_ch:
                i += 1
                break
            if ch == "\n":
                if require_closing_paren:
                    return None
                break
            i += 1
        else:
            return None
        while i < n and text[i] in " \t":
            i += 1
    if require_closing_paren:
        if i >= n or text[i] != ")":
            return None
        return dest, i + 1
    return dest, i


def _consume_link_destination_and_title(text: str, pos: int) -> tuple[str, int] | None:
    """Parse `(dest [title])` starting at '(' and return `(dest, next_pos)`."""
    if pos >= len(text) or text[pos] != "(":
        return None
    return _parse_dest_and_optional_title(text, pos + 1, require_closing_paren=True)


def _parse_reference_definitions(text_no_fences: str) -> dict[str, str]:
    """Extract CommonMark reference link definitions `[label]: dest [title]`."""
    defs: dict[str, str] = {}
    lines = text_no_fences.splitlines()
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        stripped_leading = line.lstrip(" ")
        leading_spaces = len(line) - len(stripped_leading)
        if leading_spaces <= 3 and stripped_leading.startswith("["):
            # Find unescaped ']:' on this line
            j = 1
            found_colon = -1
            while j < len(stripped_leading):
                ch = stripped_leading[j]
                if ch == "\\" and j + 1 < len(stripped_leading):
                    j += 2
                    continue
                if ch == "[":
                    break
                if ch == "]":
                    if j + 1 < len(stripped_leading) and stripped_leading[j + 1] == ":":
                        found_colon = j
                    break
                j += 1
            if found_colon > 1:
                raw_label = stripped_leading[1:found_colon]
                norm_label = _normalize_ref_label(raw_label)
                rest = stripped_leading[found_colon + 2 :]
                if not rest.strip() and i + 1 < n:
                    # Destination may appear on the immediately following line
                    next_rest = lines[i + 1].lstrip(" \t")
                    parsed = _parse_dest_and_optional_title(
                        next_rest, 0, require_closing_paren=False
                    )
                    if parsed is not None and parsed[1] == len(next_rest):
                        if norm_label and norm_label not in defs:
                            defs[norm_label] = parsed[0]
                        i += 2
                        continue
                else:
                    parsed = _parse_dest_and_optional_title(
                        rest, 0, require_closing_paren=False
                    )
                    if parsed is not None and parsed[1] == len(rest):
                        if norm_label and norm_label not in defs:
                            defs[norm_label] = parsed[0]
                        i += 1
                        continue
        i += 1
    return defs


def _iter_markdown_links(
    text: str,
    ref_defs: dict[str, str] | None = None,
) -> list[tuple[bool, str, str]]:
    """Extract inline and reference markdown links `(is_image, label, target)`."""
    links: list[tuple[bool, str, str]] = []
    n = len(text)

    def _find_matching_bracket(open_pos: int, limit: int) -> int:
        depth = 1
        k = open_pos + 1
        while k < limit and depth > 0:
            if text[k] == "\\" and k + 1 < limit:
                k += 2
                continue
            if text[k] == "[":
                depth += 1
            elif text[k] == "]":
                depth -= 1
                if depth == 0:
                    return k
            k += 1
        return -1

    def _scan(start_idx: int, end_idx: int) -> None:
        i = start_idx
        while i < end_idx:
            if text[i] == "\\" and i + 1 < end_idx:
                i += 2
                continue
            if text[i] == "`":
                tick_end = i
                while tick_end < end_idx and text[tick_end] == "`":
                    tick_end += 1
                tick_len = tick_end - i
                k = tick_end
                closed_at = -1
                while k < end_idx:
                    if text[k] == "\n" and k + 1 < end_idx and text[k + 1] == "\n":
                        break
                    if text[k] == "`":
                        m = k
                        while m < end_idx and text[m] == "`":
                            m += 1
                        if m - k == tick_len:
                            closed_at = m
                            break
                        k = m
                    else:
                        k += 1
                if closed_at != -1:
                    i = closed_at
                    continue
                i = tick_end
                continue
            is_image = False
            bracket_open = -1
            if text[i] == "!" and i + 1 < end_idx and text[i + 1] == "[":
                is_image = True
                bracket_open = i + 1
            elif text[i] == "[":
                bracket_open = i
            if bracket_open == -1:
                i += 1
                continue
            j = _find_matching_bracket(bracket_open, end_idx)
            if j == -1:
                i += 1
                continue
            label = text[bracket_open + 1 : j]
            parsed = _consume_link_destination_and_title(text, j + 1)
            if parsed is not None:
                dest, next_pos = parsed
                links.append((is_image, label, dest))
                if "![" in label or "[" in label:
                    _scan(bracket_open + 1, j)
                i = next_pos
                continue
            if ref_defs:
                # Full `[text][label]` or collapsed `[label][]` reference link
                if j + 1 < end_idx and text[j + 1] == "[":
                    ref_end = _find_matching_bracket(j + 1, end_idx)
                    if ref_end != -1:
                        ref_label = text[j + 2 : ref_end] or label
                        norm = _normalize_ref_label(ref_label)
                        if norm in ref_defs:
                            links.append((is_image, label, ref_defs[norm]))
                            if "![" in label or "[" in label:
                                _scan(bracket_open + 1, j)
                            i = ref_end + 1
                            continue
                # Shortcut `[label]` reference link (avoid matching `[label]:` definitions)
                if not (j + 1 < end_idx and text[j + 1] == ":"):
                    norm = _normalize_ref_label(label)
                    if norm in ref_defs:
                        links.append((is_image, label, ref_defs[norm]))
                        if "![" in label or "[" in label:
                            _scan(bracket_open + 1, j)
                        i = j + 1
                        continue
            i = bracket_open + 1

    _scan(0, n)
    return links


def _parse_readme_catalog_rows(
    text: str,
    ref_defs: dict[str, str] | None = None,
) -> list[tuple[str, str, str, str]]:
    """Parse catalog table rows `| [`name.ipynb`](rel) | [![Open In Colab](...)](url) | cells | ... |`."""
    rows: list[tuple[str, str, str, str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cols = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cols) < 3 or not cols[2].isdigit():
            continue
        nb_links = [lnk for lnk in _iter_markdown_links(cols[0], ref_defs) if not lnk[0]]
        colab_links = [lnk for lnk in _iter_markdown_links(cols[1], ref_defs) if not lnk[0]]
        if not nb_links or not colab_links:
            continue
        label_raw = nb_links[0][1].strip()
        if label_raw.startswith("`") and label_raw.endswith("`") and len(label_raw) >= 2:
            label = label_raw[1:-1]
        else:
            label = label_raw
        rel = nb_links[0][2]
        colab_url = colab_links[0][2]
        rows.append((label, rel, colab_url, cols[2]))
    return rows


def validate_readme(notebooks: list[Path]) -> list[str]:
    """Validate local links, notebook/cell totals, module counts, and catalog rows in README.md."""
    readme_path = ROOT / "README.md"
    if not readme_path.is_file():
        return ["README.md: file not found"]

    text = readme_path.read_text(encoding="utf-8")
    errors: list[str] = []

    text_no_fences = _strip_markdown_fences(text)
    ref_defs = _parse_reference_definitions(text_no_fences)
    seen_targets: list[str] = [
        target for _is_image, _label, target in _iter_markdown_links(text_no_fences, ref_defs)
    ]
    seen_targets.extend(ref_defs.values())

    checked_local_targets: set[str] = set()
    for target in seen_targets:
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target_rel = target.split("#", 1)[0]
        if not target_rel or target_rel in checked_local_targets:
            continue
        checked_local_targets.add(target_rel)
        resolved = (ROOT / target_rel).resolve()
        try:
            resolved.relative_to(ROOT.resolve())
        except ValueError:
            errors.append(f"README.md: local link {target!r} escapes repository root")
            continue
        if not resolved.exists():
            errors.append(f"README.md: broken local link {target!r}")

    cell_counts: dict[str, int] = {}
    total_cells = 0
    total_md = 0
    total_code = 0
    for nb_path in notebooks:
        rel = nb_path.relative_to(ROOT).as_posix()
        try:
            nb = json.loads(nb_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(nb, dict) or not isinstance(nb.get("cells"), list):
            continue
        cells = nb["cells"]
        cell_counts[rel] = len(cells)
        total_cells += len(cells)
        total_md += sum(1 for c in cells if isinstance(c, dict) and c.get("cell_type") == "markdown")
        total_code += sum(1 for c in cells if isinstance(c, dict) and c.get("cell_type") == "code")

    nb_total_match = README_NOTEBOOK_TOTAL_RE.search(text)
    if nb_total_match:
        declared_nbs = int(nb_total_match.group(1))
        if declared_nbs != len(notebooks):
            errors.append(
                f"README.md: declared Notebooks={declared_nbs}, actual={len(notebooks)}"
            )

    if ENABLE_README_CELL_COUNTS:
        cell_total_match = README_CELL_TOTAL_RE.search(text)
        if cell_total_match:
            dec_total, dec_md, dec_code = (int(g) for g in cell_total_match.groups())
            if (dec_total, dec_md, dec_code) != (total_cells, total_md, total_code):
                errors.append(
                    f"README.md: declared Células={dec_total} ({dec_md} markdown, {dec_code} código), "
                    f"actual={total_cells} ({total_md} markdown, {total_code} código)"
                )

    expected_rels = [nb_path.relative_to(ROOT).as_posix() for nb_path in notebooks]
    for folder, declared_str in README_MODULE_ROW_RE.findall(text):
        prefix = folder.rstrip("/") + "/"
        actual_count = sum(1 for rel in expected_rels if rel.startswith(prefix))
        declared_count = int(declared_str)
        if declared_count != actual_count:
            errors.append(
                f"README.md: module {folder!r} declares {declared_count} notebooks, actual={actual_count}"
            )

    catalog_rows = _parse_readme_catalog_rows(text_no_fences, ref_defs)
    if catalog_rows or "## Catálogo dos Notebooks" in text:
        seen_rels: set[str] = set()
        expected_set = set(expected_rels)
        for label, rel, colab_url, declared_cells_str in catalog_rows:
            if rel in seen_rels:
                errors.append(f"README.md: duplicate catalog row for {rel}")
                continue
            seen_rels.add(rel)
            if label != Path(rel).name:
                errors.append(
                    f"README.md: catalog row label {label!r} does not match file name {Path(rel).name!r}"
                )
            if rel not in expected_set:
                errors.append(f"README.md: catalog row references missing notebook {rel}")
                continue
            if ENABLE_README_CELL_COUNTS:
                declared_cells = int(declared_cells_str)
                actual_cells = cell_counts.get(rel)
                if actual_cells is not None and declared_cells != actual_cells:
                    errors.append(
                        f"README.md: {rel} declares {declared_cells} cells, actual={actual_cells}"
                    )
            expected_colab = COLAB_REPO_URL_PREFIX + rel
            if colab_url != expected_colab:
                errors.append(
                    f"README.md: {rel} has unexpected Colab URL {colab_url!r} "
                    f"(expected {expected_colab!r})"
                )
        for missing_rel in sorted(expected_set - seen_rels):
            errors.append(f"README.md: notebook {missing_rel} is missing from the README catalog")

    return errors


def validate_repository() -> list[str]:
    errors: list[str] = []
    notebooks = iter_notebooks()
    if not notebooks:
        errors.append("notebooks/: no .ipynb files found")
    notebook_names = {path.name for path in notebooks}
    notebook_paths = {path.resolve() for path in notebooks}

    root_notebooks = sorted(ROOT.glob("*.ipynb"))
    if root_notebooks:
        names = ", ".join(path.name for path in root_notebooks)
        errors.append(f"repository root contains notebooks; move them under notebooks/: {names}")

    for path in notebooks:
        errors.extend(validate_notebook(path, notebook_names, notebook_paths=notebook_paths))

    if notebooks:
        errors.extend(validate_catalog(notebooks))
        errors.extend(validate_readme(notebooks))

    allowed_root_entries = {
        "README.md",
        "LICENSE",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "SECURITY.md",
        "requirements-base.txt",
        "requirements.txt",
        "requirements-gpu.txt",
        ".gitignore",
        ".github",
        "tools",
        "tests",
        "notebooks",
        ".git",
    }

    for path in sorted(ROOT.glob("*")):
        if path.name in allowed_root_entries:
            continue
        if path.is_file() and path.suffix.lower() in {".md", ".txt"}:
            errors.append(f"{path}: documentation must be consolidated into README.md")

    return errors


def main() -> int:
    errors = validate_repository()
    if errors:
        print("Notebook validation failed:")
        for error in errors:
            print(f"- {_sanitize_diagnostic_text(error)}")
        return 1

    print(f"Notebook validation passed: {len(iter_notebooks())} notebooks checked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
