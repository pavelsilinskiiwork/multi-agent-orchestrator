"""What generated code may contain. Checked by the supervisor on every artifact before anything runs it.

This is a static filter on the shape of the code (an AST walk), not a sandbox: it refuses the obvious things
(imports outside an allow-list, eval/exec/open, dunder attribute tricks), and the README says what it does not stop.
"""

from __future__ import annotations

import ast

ALLOWED_IMPORTS = {"re", "math", "itertools", "functools", "collections", "string", "textwrap", "typing"}
FORBIDDEN_NAMES = {"eval", "exec", "compile", "open", "__import__", "input", "breakpoint", "globals", "locals", "vars"}


def check_code(code: str, function: str) -> list[str]:
    """Problems with the code; an empty list means it may be assembled and run."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [f"syntax error: {e.msg} (line {e.lineno})"]
    problems: list[str] = []
    defined = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            defined.add(node.name)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            pass
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            pass  # a docstring
        else:
            problems.append(f"top level may only contain imports and function definitions (found {type(node).__name__})")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            problems += [f"import not allowed: {a.name}" for a in node.names if a.name.split(".")[0] not in ALLOWED_IMPORTS]
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                problems.append(f"import not allowed: {node.module or '.'}")
        elif isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            problems.append(f"name not allowed: {node.id}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            problems.append(f"attribute not allowed: {node.attr}")
    if function not in defined:
        problems.append(f"the code must define a function named {function}")
    return sorted(set(problems))
