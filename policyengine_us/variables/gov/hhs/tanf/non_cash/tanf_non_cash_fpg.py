from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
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
    reference = (
        # The 2016 table by household size.
        "https://www.govinfo.gov/content/pkg/FR-2016-01-25/pdf/2016-01450.pdf#page=1",
        # SNAP's limits from that table, with Guam and the Virgin Islands
        # among the 48 states.
        "https://fns-prod.azureedge.us/sites/default/files/resource-files/FY17-Income-Eligibility-Standards.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        n = spm_unit("tanf_non_cash_unit_size", period)

        # Like snap_fpg, this reads HHS's published table for 2016, when the
        # steps between household sizes weren't equal.
        def monthly_fpg(state_group, guideline_date):
            return fpg(n, state_group, guideline_date, parameters) / MONTHS_IN_YEAR

        return in_guideline_year(spm_unit, period, parameters, monthly_fpg)


def tanf_non_cash_fpg_amounts(spm_unit, period, parameters):
    """Yearly poverty guideline for the first person and for each additional person.

    In 2016 the second amount holds only above eight people.
    """

    def first_person(state_group, guideline_date):
        return parameters(guideline_date).gov.hhs.fpg.first_person[state_group]

    def additional_person(state_group, guideline_date):
        return parameters(guideline_date).gov.hhs.fpg.additional_person[state_group]

    return (
        in_guideline_year(spm_unit, period, parameters, first_person),
        in_guideline_year(spm_unit, period, parameters, additional_person),
    )


def in_guideline_year(spm_unit, period, parameters, amount):
    """amount(state_group, guideline_date) for the guidelines each state uses this month."""
    # States re-base their BBCE standards to a new year's poverty
    # guidelines on their own schedule: most follow the federal
    # October fiscal-year cycle, while e.g. Washington re-bases each
    # April 1 (WAC 388-414-0001(2)(a)(ii)). The month each state
    # starts using the current calendar year's guidelines is a
    # parameter; before it, the prior year's guidelines apply.
    # snap_fpg encodes the same guidelines on the fixed federal October
    # cycle; this function generalizes it with a per-state cutover month.
    # Keep the two in sync.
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
    return where(
        period.start.month >= start_month,
        amount(state_group, f"{year}-01-01"),
        amount(state_group, f"{year - 1}-01-01"),
    )
