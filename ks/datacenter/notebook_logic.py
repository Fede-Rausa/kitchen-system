"""Pure logic for Notebook file validation and safe AST arithmetic calculator."""

import ast
from pathlib import Path
import re

MAX_EXPR_LENGTH = 200
MAX_AST_NODES = 100
MAX_EXPONENT = 1000
_VALID_NOTE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{0,63}\.(txt|md)$", re.IGNORECASE)


def validate_note_filename(name: str) -> str:
    """Validate a .txt or .md note filename without path traversal. In: name (str). Out: clean filename (str)."""
    cleaned = Path(str(name).strip()).name
    if not cleaned:
        raise ValueError("Note filename cannot be empty.")
    if "." not in cleaned:
        cleaned = f"{cleaned}.txt"
    if not _VALID_NOTE_RE.match(cleaned):
        raise ValueError(f"Invalid note filename '{name}': use letters/numbers and .txt or .md.")
    return cleaned


def safe_resolve_note_path(notes_dir: Path | str, filename: str) -> Path:
    """Resolve a note path strictly inside notes_dir. In: notes_dir (Path|str), filename (str). Out: Path."""
    clean = validate_note_filename(filename)
    base = Path(notes_dir).resolve()
    target = (base / clean).resolve()
    if target.parent != base:
        raise ValueError(f"Invalid note path: '{filename}'")
    return target


def safe_evaluate_arithmetic(expression: str) -> float | int:
    """Safely evaluate an arithmetic expression via AST without eval(). In: expression (str). Out: numeric result (int|float)."""
    raw = str(expression).strip()
    if not raw:
        raise ValueError("Expression cannot be empty.")
    if len(raw) > MAX_EXPR_LENGTH:
        raise ValueError(f"Expression exceeds maximum length of {MAX_EXPR_LENGTH} characters.")

    normalized = raw.replace("^", "**")
    tree = ast.parse(normalized, mode="eval")
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_AST_NODES:
        raise ValueError("Expression is too complex.")

    result = _eval_ast_node(tree.body)
    if isinstance(result, float) and result.is_integer():
        return int(result)
    return result


def _eval_ast_node(node: ast.AST) -> float | int:
    """Recursively evaluate an allowed AST arithmetic node. In: node (ast.AST). Out: int|float."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp):
        val = _eval_ast_node(node.operand)
        if isinstance(node.op, ast.UAdd):
            return +val
        if isinstance(node.op, ast.USub):
            return -val
        raise ValueError("Unsupported unary operator.")
    if isinstance(node, ast.BinOp):
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            return left // right
        if isinstance(node.op, ast.Mod):
            return left % right
        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_EXPONENT:
                raise ValueError(f"Exponent exceeds safe limit ({MAX_EXPONENT}).")
            return left ** right
        raise ValueError("Unsupported binary operator.")
    raise ValueError("Only arithmetic numbers and + - * / // % ** operators are allowed.")
