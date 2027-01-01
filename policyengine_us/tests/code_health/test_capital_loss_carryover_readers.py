"""Formulas read total_long_term_capital_loss_carryover, not one of its parts.

`long_term_capital_loss_carryover` holds a carryover whose origin isn't
entered. A person's own carryover and one from a terminated estate or trust
have inputs of their own, so a formula that reads one of the three misses the
other two. The same holds for the two short-term inputs.

The check finds the name, not its use. It looks for a string that is exactly an
input's name in the package's Python files, so a label with nothing but that
name fails too. In the parameters it looks for a value with that name, and it
passes over keys. It doesn't see a name that a formula puts together, as an
f-string does. It reads syntax trees and YAML without importing the model.
"""

import ast
from pathlib import Path

import yaml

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
    # The totals share this helper. It looks for the inputs in which a spouse
    # enters what is left of a loss, of either holding period.
    f"{CAPITAL_GAINS}/_carryover_entries.py": {
        "long_term_capital_loss_carryover",
        "own_long_term_capital_loss_carryover",
        "own_short_term_capital_loss_carryover",
    },
}
INPUTS = set().union(*PARTS.values())


def python_reads(source: str) -> set[str]:
    return {
        node.value
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and node.value in INPUTS
    }


def yaml_reads(text: str) -> set[str]:
    def values(node):
        if isinstance(node, (dict, list)):
            for child in node.values() if isinstance(node, dict) else node:
                yield from values(child)
        elif isinstance(node, str):
            yield node

    return INPUTS.intersection(values(yaml.safe_load(text)))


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
        "2027-01-01:\n  - 'own_short_term_capital_loss_carryover'\n"
    ) == {
        "long_term_capital_loss_carryover",
        "own_long_term_capital_loss_carryover",
        "own_short_term_capital_loss_carryover",
    }
    assert not yaml_reads(
        "description: Not long_term_capital_loss_carryover.\n"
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
