import numpy as np

from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


def receives_public_income_maintenance(person, period):
    """Check reported receipt without calculating TANF, which depends on SSP."""
    receipt = person("ssi_receives_public_income_maintenance", period.this_year)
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
