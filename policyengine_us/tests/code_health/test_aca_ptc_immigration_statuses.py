"""From 2027 the premium tax credit names the immigration statuses it allows.

26 U.S.C. 36B(e)(2)(B), added by Public Law 119-21, section 71301(b), lists who
is in. ``gov.aca.ineligible_immigration_statuses`` lists who is out, so a value
added to ``ImmigrationStatus`` would get the credit until someone listed it.
YAML cases can't see a value that they don't name. This check reads the two
source files and never builds the model.
"""

import ast
import datetime
from pathlib import Path

import yaml

PACKAGE = Path(__file__).resolve().parents[2]
ENUM_FILE = PACKAGE / "variables/household/demographic/person/immigration_status.py"
LIST_FILE = PACKAGE / "parameters/gov/aca/ineligible_immigration_statuses.yaml"
SECTION_71301_START = datetime.date(2027, 1, 1)
CREDIT_STATUSES = {
    "CITIZEN",
    "LEGAL_PERMANENT_RESIDENT",
    "CUBAN_HAITIAN_ENTRANT",
    "COFA_RESIDENT",
}


def immigration_statuses() -> set:
    tree = ast.parse(ENUM_FILE.read_text())
    [enum] = [
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ImmigrationStatus"
    ]
    return {
        target.id
        for node in enum.body
        if isinstance(node, ast.Assign)
        for target in node.targets
    }


def test_only_the_statutory_statuses_keep_the_credit_from_2027():
    values = yaml.safe_load(LIST_FILE.read_text())["values"]
    in_effect_in_2027 = max(date for date in values if date <= SECTION_71301_START)
    statuses = immigration_statuses()
    for date, ineligible in values.items():
        if date < in_effect_in_2027:
            continue
        assert statuses - set(ineligible) == CREDIT_STATUSES, (
            f"The {date} entry of {LIST_FILE.name} must bar every status that "
            "26 U.S.C. 36B(e)(2)(B) doesn't name. List the new status there."
        )
        assert set(ineligible) <= statuses, (
            f"The {date} entry of {LIST_FILE.name} names an unknown status."
        )
