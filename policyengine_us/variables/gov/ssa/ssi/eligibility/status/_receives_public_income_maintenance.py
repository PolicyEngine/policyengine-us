import numpy as np
from policyengine_core.errors import VariableNotFoundError
from policyengine_core.periods import MONTH

from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def reported_aid(person, period):
    """Whether the entries report public income maintenance in this month.

    A person's entry for the month comes first. A month without one takes
    the yearly answer.
    """
    receipt = person("ssi_receives_public_income_maintenance", period.this_year)
    name = "ssi_public_income_maintenance_in_month"
    if period.unit != MONTH:
        return receipt
    try:
        entered = reported(person, name, period)
    except VariableNotFoundError:
        # Reduced SSI systems may define only the yearly input.
        return receipt
    if not np.any(entered):
        return receipt
    entry = person(name, period)
    return np.where(entered & (entry >= 0), entry > 0, receipt)


def receives_public_income_maintenance(person, period):
    """Check reported receipt without calculating TANF, which depends on SSP."""
    receipt = reported_aid(person, period)
    oklahoma = person.household("state_code_str", period.this_year) == "OK"
    if not np.any(oklahoma):
        return receipt
    unit = person.spm_unit.reference_entity
    payment = monthly_input(unit, period, "ok_tanf")
    if payment is None:
        payment = annual_input(unit, period, "ok_tanf")
    if payment is None:
        return receipt
    # A grant for a multi-person unit cannot identify which children
    # receive TANF. Rely on the individual flag for those children.
    return receipt | (oklahoma & unit.project((unit.nb_persons() == 1) & (payment > 0)))
