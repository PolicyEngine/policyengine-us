from policyengine_us.model_api import MONTHS_IN_YEAR, max_, where
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)


def monthly_charge(person, period):
    """Monthly Louisiana CCAP bill, preserving explicit free care."""
    year = period.this_year
    charge = person("pre_subsidy_childcare_expenses", period)
    entered = reports_childcare_charge(person, year)
    if not entered.any():
        return charge

    unit = person.spm_unit
    total = unit("spm_unit_pre_subsidy_childcare_expenses", year)
    annual = person("pre_subsidy_childcare_expenses", year)
    remainder = max_(total - unit.sum(where(entered, annual, 0)), 0)

    # With invoices, only scheduled members can account for the balance.
    # Otherwise restore the usual split suppressed by another unit's inputs.
    scheduled = (person("childcare_days_per_week", year) > 0) | (
        person("childcare_hours_per_week", year) > 0
    )
    shares = ~entered & where(
        itemizes_childcare_charges(unit, year),
        scheduled,
        person("shares_childcare_bill", year),
    )
    share = remainder / max_(unit.sum(shares), 1)
    return where(shares, share / MONTHS_IN_YEAR, charge)
