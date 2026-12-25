"""Credit formulas must honor both names even when Core supplies defaults."""

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]


def test_formulas_use_has_taxpayer_number():
    violations = []
    for folder in ("variables", "reforms"):
        for path in (PACKAGE / folder).rglob("*.py"):
            # The deprecated alias itself must delegate to the canonical input.
            if path == PACKAGE / "variables/household/demographic/person/has_itin.py":
                continue
            source = path.read_text()
            if "has_tin" not in source:
                continue
            for call in ast.walk(ast.parse(source)):
                if not isinstance(call, ast.Call) or not call.args:
                    continue
                # has_tin's input resolution inspects its own holder.
                if (
                    isinstance(call.func, ast.Attribute)
                    and call.func.attr == "get_holder"
                ):
                    continue
                if (
                    isinstance(call.args[0], ast.Constant)
                    and call.args[0].value == "has_tin"
                ):
                    violations.append(f"{path.relative_to(PACKAGE)}:{call.lineno}")
    assert not violations, "Use has_taxpayer_number instead: " + ", ".join(violations)
