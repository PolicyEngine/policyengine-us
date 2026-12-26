from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_claiming_tax_unit_value,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class medicaid_income_level(Variable):
    value_type = float
    entity = Person
    label = "Medicaid/CHIP-related income level"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.603",
        "https://www.medicaid.gov/state-resource-center/mac-learning-collaboratives/downloads/household-composition-and-income-training.pdf",
    )

    def formula(person, period, parameters):
        income = person("medicaid_household_income", period)
        size = person("medicaid_household_size", period)
        state_group = person.household("state_group_str", period)
        return income / fpg(size, state_group, period, parameters)


def medicaid_income_eligible(
    person, period, parameters, income_limit, *, florida_category=None, chip=False
):
    """Apply one monthly whole-dollar ceiling convention in every state.

    With ``chip``, the test uses the CHIP household size and income level,
    which follow the state's CHIP election for a pregnant household member
    (42 CFR 457.315(a), plan page CS15).

    Under 42 CFR 435.603(h)(1) and (h)(2), use reported current monthly
    household income for applicants and for enrollees in states using
    monthly income at renewal. Otherwise retain the annual average.
    If the monthly test fails, paragraph (i) allows taxable-year income
    below the poverty line to qualify under the same group limit.

    The MAGI standards are inclusive: household income "at or below" the
    standard qualifies (42 CFR 435.110(b), 435.116(b), 435.118(b),
    435.119(b)(5), 435.222(b), and 457.310(b)(1)).

    This convention applies only to the MAGI Medicaid category and CHIP
    financial-criteria variables that call this helper. Non-MAGI pathways
    (the optional senior or disabled group and the medically needy group)
    and other direct consumers of medicaid_income_level (state programs,
    CHIP premiums, and the Basic Health Program) are unchanged and compare
    the raw ratio against their limits; a follow-up issue tracks them.

    States apply those standards through published monthly dollar tables.
    Missouri's MAGI Appendix A converts each FPL percentage to a monthly
    amount and rounds it up to the next whole dollar, and countable income
    "cannot exceed" the table amount. For example, the Adult Expansion Group
    column (133% FPL plus the 5-percentage-point MAGI disregard, a 1.38
    ratio) for a household of 5 is $4,448.20 exactly and $4,449 in the
    7/1/2026-3/31/2027 table:
    https://dssmanuals.mo.gov/wp-content/uploads/2019/03/MAGIappendix-a.pdf#page=1
    https://dssmanuals.mo.gov/family-mo-healthnet-magi/1810-000-00/1810-020-00/1810-020-10/
    https://dssmanuals.mo.gov/family-mo-healthnet-magi/1805-000-00/1805-030-00/1805-030-20/1805-030-20-20/1805-030-20-20-05/

    This function applies that round-up convention uniformly. It is a modeling
    approximation, not an assertion that every state rounds identically:
    against a state that publishes an exact or annual standard (for example,
    California's DHCS program income eligibility comparison chart,
    https://www.dhcs.ca.gov/services/HACCP/Documents/Program-Income-Eligibility-Comparison2025.pdf#page=1)
    it admits up to $0.99 of monthly income above the exact standard, and it
    does not reproduce tables that additionally round the monthly FPG base
    before multiplying. For example, California's ACWDL 26-01 Enclosure 1
    publishes $4,799 per month for 266% FPL at a household size of 2 in
    2026, while this convention gives $4,797 (21,640 x 2.66 / 12 = 4,796.87,
    rounded up):
    https://www.dhcs.ca.gov/services/medi-cal-resources/medi-cal-eligibility-division/all-county-welfare-directors-medi-cal-eligibility-division-information-letters/2026-fpl-calculation-chart-monthly-values-enclosure-1/
    """
    program = "chip" if chip else "medicaid"
    income = person(f"{program}_income_level", period)

    household_size = person(f"{program}_household_size", period)
    annual_fpg = fpg(
        household_size,
        person.household("state_group_str", period),
        period,
        parameters,
    )
    monthly_limit = annual_fpg * income_limit / MONTHS_IN_YEAR
    if florida_category is not None:
        # Use the year-end schedule for this annual income test.
        florida = parameters(period.stop).gov.states.fl.dcf.medicaid.income_limits
        if florida.schedule_available:
            state = person.household("state_code_str", period)
            uses_florida_schedule = (state == "FL") & (
                household_size >= florida.min_household_size
            )
            table_size = np.clip(
                household_size, florida.min_household_size, florida.max_household_size
            )
            additional_people = max_(household_size - florida.max_household_size, 0)
            listed_fpl = florida.fpl[table_size]
            monthly_fpl = listed_fpl + additional_people * florida.additional_person.fpl
            additional_person = getattr(florida.additional_person, florida_category)

            # The table already includes each listed row's disregards. Extend
            # them using Appendix A-7's separate whole-dollar round-ups.
            magi_disregard = np.ceil(monthly_fpl * 5 / 100)
            florida_limit = (
                getattr(florida, florida_category)[table_size]
                + additional_people * additional_person
                + magi_disregard
                - np.ceil(listed_fpl * 5 / 100)
            )
            if florida_category != "older_child":
                florida_limit += np.ceil(monthly_fpl * 6 / 100) - np.ceil(
                    listed_fpl * 6 / 100
                )
            elif (
                "is_pregnant_for_medicaid"
                in parameters(period).gov.hhs.medicaid.eligibility.categories.covered
            ):
                # 42 CFR 435.603(d)(4) reserves the MAGI disregard for the
                # highest applicable standard. Pregnancy has the higher cutoff.
                florida_limit -= where(
                    person("is_pregnant_for_medicaid_nfc", period), magi_disregard, 0
                )
            monthly_limit = where(uses_florida_schedule, florida_limit, monthly_limit)
    # Stabilize the calculated limit at cent precision before ceiling it, so
    # floating-point noise cannot turn an exact whole dollar into an extra dollar.
    monthly_limit = np.ceil(np.round(monthly_limit, 2))
    effective_limit = monthly_limit * MONTHS_IN_YEAR / annual_fpg
    # Use the same inclusive comparison for every state. Matching the stored
    # ratio's precision admits the exact limit without an isclose tolerance
    # that could also admit distinguishable income above the limit.
    annual_test = income <= np.asarray(effective_limit, dtype=income.dtype)
    reported = person("medicaid_current_monthly_household_income", period)
    # Territories with a placeholder zero guideline retain the annual test.
    has_reported = (reported >= 0) & (annual_fpg > 0)
    if not has_reported.any():
        return annual_test

    monthly_test = reported <= monthly_limit
    # For 435.603(i), use the taxpayer's family under 26 CFR 1.36B-1(d)-(e).
    # We retain Medicaid's family size, including expected children, because
    # paragraph (i) specifies tax household income but does not specify size.
    taxable_year_level = person.tax_unit("tax_unit_medicaid_income_level", period)
    known_claim = person("medicaid_has_known_claiming_tax_unit", period)
    claimed_elsewhere = person("claimed_as_dependent_on_another_return", period)
    if known_claim.any():
        claimant_level = medicaid_claiming_tax_unit_value(
            person, period, person("medicaid_income_level", period)
        )
        taxable_year_level = where(
            known_claim,
            claimant_level.astype(taxable_year_level.dtype),
            taxable_year_level,
        )
    threshold = parameters(period).gov.hhs.medicaid.income.taxable_year_income_threshold
    taxable_year_test = (
        (known_claim | ~claimed_elsewhere)
        & (taxable_year_level < threshold)
        & (
            taxable_year_level
            <= np.asarray(effective_limit, dtype=taxable_year_level.dtype)
        )
    )
    return where(has_reported, monthly_test | taxable_year_test, annual_test)


def medicaid_child_income_limit(person, period, category, income_limit):
    """Return a child's Medicaid income limit, given any other coverage.

    Some states' only income-based route for children above their ordinary
    Medicaid standard is the optional targeted low-income children group, which
    takes uninsured children only (42 CFR 435.4 and 435.229). Groups with their
    own tests, such as children in public foster care, are separate. For those
    states, ``category.income_limit_with_other_coverage`` holds the ordinary
    standard, which applies to a child with other coverage. Elsewhere it is
    infinite.
    """
    state = person.household("state_code_str", period)
    limit_with_other_coverage = category.income_limit_with_other_coverage[state]
    has_other_coverage = person("medicaid_child_has_other_coverage", period)
    return where(
        has_other_coverage,
        min_(income_limit, limit_with_other_coverage),
        income_limit,
    )
