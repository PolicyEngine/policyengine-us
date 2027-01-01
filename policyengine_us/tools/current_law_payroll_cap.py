"""Copies of the Social Security payroll cap that reforms of the cap leave alone.

Owners' draw can keep the current-law cap when a reform removes or changes
it, and the employer payroll tax response holds employer cost at current-law
taxes on it. Each copy is made as soon as the parameters load, with the cap's
values and its uprating metadata, so core grows it from the projected NAWI as
it grows the cap.
"""

import copy

from policyengine_core.parameters import ParameterNode

CURRENT_LAW_PAYROLL_CAP_COPIES = {
    "gov.contrib.ssa.owners_draw.current_law_cap": (
        "Current-law OASDI cap preserved for owners' draw"
    ),
    "gov.simulation.employer_payroll_tax_incidence.current_law_cap": (
        "Current-law OASDI cap the employer payroll tax response holds cost at"
    ),
}


def add_current_law_payroll_cap_copies(parameters: ParameterNode) -> None:
    """Add a copy of ``gov.irs.payroll.social_security.cap`` at each path."""
    cap = parameters.gov.irs.payroll.social_security.cap
    for path, label in CURRENT_LAW_PAYROLL_CAP_COPIES.items():
        cap_copy = cap.clone()
        cap_copy.name = path
        # The clone shares the cap's nested metadata, such as its growth
        # block; each copy takes its own, so a change to the cap's leaves it.
        cap_copy.metadata = copy.deepcopy(cap.metadata)
        cap_copy.metadata.update(label=label, economy=False)
        parent_path, _, child_name = path.rpartition(".")
        parameters.get_child(parent_path).add_child(child_name, cap_copy)
