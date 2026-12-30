"""Formulas read total_long_term_capital_loss_carryover, not one of its parts.

`long_term_capital_loss_carryover` holds a carryover whose origin isn't
entered. A person's own carryover and one from a terminated estate or trust
have inputs of their own, so a formula that reads one of the three misses the
other two. The same holds for the two short-term inputs.

The check looks for a string constant equal to an input's name in the
package's Python files, and for a list entry with that name in its parameters.
It reads text and syntax trees without importing the model.
"""

import ast
import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2]
TESTS = PACKAGE / "tests"
CAPITAL_GAINS = "variables/household/income/person/capital_gains"
PARTS = {
    f"{CAPITAL_GAINS}/total_long_term_capital_loss_carryover.py": {
        "long_term_capital_loss_carryover",
        "own_long_term_capital_loss_carryover",
        "estate_or_trust_long_term_capital_loss_carryover",
    },
    f"{CAPITAL_GAINS}/total_short_term_capital_loss_carryover.py": {
        "own_short_term_capital_loss_carryover",
        "estate_or_trust_short_term_capital_loss_carryover",
    },
}
INPUTS = set().union(*PARTS.values())
YAML_ENTRY = re.compile(r"(?:^\s*-|[\[,])\s*(\w+)\s*(?=$|[\],])", re.MULTILINE)


def python_reads(source: str) -> set[str]:
    return {
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and node.value in INPUTS
    }


def yaml_reads(text: str) -> set[str]:
    code = "\n".join(line.split("#", 1)[0].rstrip() for line in text.splitlines())
    return INPUTS.intersection(YAML_ENTRY.findall(code))


def test_the_scan_finds_reads_and_passes_other_mentions():
    assert python_reads(
        'person("long_term_capital_loss_carryover", period)\n'
        'adds = ["own_short_term_capital_loss_carryover"]\n'
    ) == {"long_term_capital_loss_carryover", "own_short_term_capital_loss_carryover"}
    assert not python_reads(
        "class long_term_capital_loss_carryover(Variable):\n"
        '    documentation = "Not own_long_term_capital_loss_carryover."\n'
        'person("total_long_term_capital_loss_carryover", period)\n'
    )
    assert yaml_reads(
        "2025-01-01:\n  - long_term_capital_loss_carryover  # a comment\n"
        "2026-01-01: [ssi, own_long_term_capital_loss_carryover]\n"
    ) == {"long_term_capital_loss_carryover", "own_long_term_capital_loss_carryover"}
    assert not yaml_reads(
        "2025-01-01:\n  - total_long_term_capital_loss_carryover\n"
        "  # - long_term_capital_loss_carryover\n"
    )


def test_only_the_totals_read_the_carryover_inputs():
    reads = {}
    for folder, pattern, find in [
        (PACKAGE, "*.py", python_reads),
        (PACKAGE / "parameters", "*.yaml", yaml_reads),
    ]:
        for path in folder.rglob(pattern):
            if TESTS in path.parents:
                continue
            text = path.read_text(encoding="utf-8")
            if "term_capital_loss_carryover" in text and (found := find(text)):
                reads[path.relative_to(PACKAGE).as_posix()] = found
    assert reads == PARTS, (
        "Read total_long_term_capital_loss_carryover or "
        "total_short_term_capital_loss_carryover, so that a carryover counts "
        "under whichever input it was entered."
    )
