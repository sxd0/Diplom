import ast
from pathlib import Path


def test_inner_layers_do_not_import_outer_layers():
    forbidden = {
        "domain": (
            "fastapi",
            "sqlalchemy",
            "httpx",
            "app.api",
            "app.infrastructure",
            "app.application",
        ),
        "application": ("fastapi", "sqlalchemy", "httpx", "app.api", "app.infrastructure"),
    }
    for layer, prefixes in forbidden.items():
        for path in Path("app", layer).glob("*.py"):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                names = (
                    [x.name for x in node.names]
                    if isinstance(node, ast.Import)
                    else [node.module or ""]
                    if isinstance(node, ast.ImportFrom)
                    else []
                )
                assert not any(n == p or n.startswith(p + ".") for n in names for p in prefixes), (
                    path
                )
