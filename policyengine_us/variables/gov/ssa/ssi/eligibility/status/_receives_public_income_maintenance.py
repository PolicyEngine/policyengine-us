import numpy as np
from policyengine_core.errors import VariableNotFoundError
from policyengine_core.periods import MONTH

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


def reported_aid(person, period):
    """Whether the entries report public income maintenance in this month.

    The entries by the month count for a person who has all twelve. For
    everybody else the yearly entry holds for each month of the year.
    """
    year = period.this_year
    receipt = person("ssi_receives_public_income_maintenance", year)
    name = "ssi_public_income_maintenance_in_month"
    if period.unit != MONTH:
        return receipt
    months = year.get_subperiods(MONTH)
    try:
        if not all(has_input_for_period(person.simulation, name, m) for m in months):
            return receipt
    except VariableNotFoundError:
        # Reduced SSI systems may define only the yearly input.
        return receipt
    entries = np.asarray([person(name, m) for m in months])
    complete = np.all(entries >= 0, axis=0)
    return np.where(complete, entries[period.start.month - 1] > 0, receipt)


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
