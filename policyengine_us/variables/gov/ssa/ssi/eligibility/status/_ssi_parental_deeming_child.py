from policyengine_us.model_api import where
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_is_married,
)


def monthly_child_status(person, period, *, include_birthday=False, fallback=None):
    """Use each person's entered age, retaining annual status on missing rows."""
    if fallback is None:
        fallback = person("is_child", period.this_year)
    entered = monthly_input(person, period, "monthly_age")
    if entered is None:
        return fallback
    age = person("age_in_month", period)
    child = age < 18
    if include_birthday:
        # 20 CFR 416.1165(g)(7) and He-W 652.03(q). Neither an annual
        # age nor another person's input establishes a 17-to-18 transition.
        previous = monthly_input(person, period.last_month, "monthly_age")
        if previous is not None:
            child = child | ((entered == 18) & (previous == 17))
    supplied = (entered > 0) | person(
        "medicaid_ltss_monthly_age_explicit_marker", period
    )
    return where(supplied, child, fallback)


def _ssi_parental_deeming_child(person, period, *, child=None):
    # SSI excludes married minors and minors who head a household.
    # 42 USC 1382c(c), (f)(2)(A) and 20 CFR 416.1101, 416.1165, 416.1856.
    year = period.this_year
    if child is None:
        child = person("is_child", year)
    return child & ~_ssi_is_married(person, year) & ~person("is_household_head", year)
