"""A reform that replaces a variable must state its eligibility test.

Core copies most of a variable's attributes to the variable that replaces it, but
not ``defined_for``. A replacement that leaves it out applies to everyone, so a
child amount can reach adults and one state's amount can reach every household.
Write the test again, or ``defined_for = None`` with the reason it doesn't apply.
This checks that a test is stated, not that it is the right one.
"""

import ast

from policyengine_us.model_api import REPO


def class_attributes(node: ast.ClassDef) -> set[str]:
    return {
        target.id
        for statement in node.body
        if isinstance(statement, ast.Assign)
        for target in statement.targets
        if isinstance(target, ast.Name)
    }


def classes(path):
    return [
        node
        for node in ast.walk(ast.parse(path.read_text(), filename=str(path)))
        if isinstance(node, ast.ClassDef)
    ]


def gated_variables() -> set[str]:
    return {
        node.name
        for path in (REPO / "variables").glob("**/*.py")
        if "defined_for" in path.read_text()
        for node in classes(path)
        if "defined_for" in class_attributes(node)
    }


def test_reforms_state_the_eligibility_test_of_each_variable_they_replace():
    gated = gated_variables()
    assert "ctc_qualifying_child" in gated
    missing = [
        f"{path.relative_to(REPO)}:{node.lineno} {node.name}"
        for path in sorted((REPO / "reforms").glob("**/*.py"))
        for node in classes(path)
        if node.name in gated and "defined_for" not in class_attributes(node)
    ]
    assert not missing, (
        "These reform variables replace one that has defined_for, and don't "
        "state it:\n" + "\n".join(missing)
    )
