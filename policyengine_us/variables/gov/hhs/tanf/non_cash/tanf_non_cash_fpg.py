from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_income_standard_helpers import (
    SNAP_CONTIGUOUS_US_GUIDELINE_AREAS,
)


class tanf_non_cash_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "TANF non-cash federal poverty guideline"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Monthly federal poverty guideline underlying the TANF non-cash "
        "(SNAP BBCE) income standards, using the guideline vintage each "
        "state's standard is based on in this month."
    )

    def formula(spm_unit, period, parameters):
        n = spm_unit("tanf_non_cash_unit_size", period)
        p1, pn = tanf_non_cash_fpg_amounts(spm_unit, period, parameters)
        return (p1 + pn * (n - 1)) / MONTHS_IN_YEAR


def tanf_non_cash_fpg_amounts(spm_unit, period, parameters):
    """Yearly poverty guideline for the first person and for each additional person."""
    # States re-base their BBCE standards to a new year's poverty
    # guidelines on their own schedule: most follow the federal
    # October fiscal-year cycle, while e.g. Washington re-bases each
    # April 1 (WAC 388-414-0001(2)(a)(ii)). The month each state
    # starts using the current calendar year's guidelines is a
    # parameter; before it, the prior year's guidelines apply.
    state = spm_unit.household("state_code_str", period.this_year)
    start_month = parameters(
        period
    ).gov.hhs.tanf.non_cash.income_limit.fpg_year_start_month[state]
    state_group = spm_unit.household("state_group_str", period.this_year)
    # HHS publishes no poverty guidelines for Guam or the Virgin Islands
    # and leaves each program to choose a set (83 FR 2643). SNAP's own
    # standards for both use the 48-state guidelines (7 CFR
    # 273.9(a)(1)(i) and (a)(2)(i)), and USDA states BBCE limits as
    # percentages of the poverty guidelines. Using that set here is an
    # inference: no source read for this names the set for BBCE. It
    # replaces the territories' zero placeholders in gov.hhs.fpg.
    state_group = np.where(
        np.isin(state_group, SNAP_CONTIGUOUS_US_GUIDELINE_AREAS),
        "CONTIGUOUS_US",
        state_group,
    )
    year = period.start.year

    # snap_monthly_fpg_amounts in
    # variables/gov/usda/snap/income/snap_income_standard_helpers.py
    # encodes the same guideline arithmetic on the fixed federal October
    # cycle; this function generalizes it with a per-state cutover month.
    # Keep the two in sync.
    def amounts(guideline_year):
        p_fpg = parameters(f"{guideline_year}-01-01").gov.hhs.fpg
        return p_fpg.first_person[state_group], p_fpg.additional_person[state_group]

    uses_this_year = period.start.month >= start_month
    p1, pn = amounts(year)
    earlier_p1, earlier_pn = amounts(year - 1)
    return where(uses_this_year, p1, earlier_p1), where(uses_this_year, pn, earlier_pn)
