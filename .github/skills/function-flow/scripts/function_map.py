"""Print a map of functions per file with their one-line summary, In and Out.

Usage:
  python function_map.py [folder ...]        # default: ks
  python function_map.py ks/ui --missing     # only functions without docstring
  python function_map.py ks --check          # exit 1 if any function lacks a docstring
"""
import ast
import sys
from pathlib import Path


def iter_functions(tree):
    """Yield (qualified name, node) for every function and method. In: ast tree. Out: iterator."""
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            yield f"class {node.name}", node
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield f"{node.name}.{sub.name}", sub


def summary_of(node):
    """Return first docstring line of a node or ''. In: ast node. Out: str."""
    doc = ast.get_docstring(node)
    return doc.splitlines()[0] if doc else ""


def args_of(node):
    """Return argument names without self. In: function node. Out: str like 'a, b'."""
    names = [a.arg for a in node.args.args if a.arg != "self"]
    return ", ".join(names)


def map_file(path, only_missing):
    """Collect printable lines for one file. In: Path, bool. Out: (lines, number of missing docstrings)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    lines, missing = [], 0
    header = next((l for l in path.read_text(encoding="utf-8").splitlines() if l.startswith("# FLOW:")), None)
    for name, node in iter_functions(tree):
        if name.startswith("class "):
            continue
        doc = summary_of(node)
        if not doc:
            missing += 1
        if only_missing and doc:
            continue
        lines.append(f"  {name}({args_of(node)})" + (f" - {doc}" if doc else "  !! NO DOCSTRING"))
    return header, lines, missing


def main(argv):
    """Run the CLI. In: argv list. Out: exit code (int)."""
    only_missing = "--missing" in argv
    check = "--check" in argv
    folders = [a for a in argv if not a.startswith("--")] or ["ks"]
    total_missing = 0
    for folder in folders:
        for path in sorted(Path(folder).rglob("*.py")):
            header, lines, missing = map_file(path, only_missing)
            total_missing += missing
            if lines or header:
                print(path)
                if header:
                    print(f"  {header}")
                print("\n".join(lines))
    print(f"\nfunctions without docstring: {total_missing}")
    return 1 if (check and total_missing) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
