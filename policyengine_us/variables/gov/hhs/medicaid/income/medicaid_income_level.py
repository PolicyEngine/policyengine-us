from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    medicaid_claimed_by_absent_parent,
    medicaid_claiming_tax_unit_value,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income import (
    annual_income_in_cents,
    calculated_medicaid_household_income,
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
        level = income / fpg(size, state_group, period, parameters)
        if period.start.year < 2014:
            return level
        claimed = medicaid_claimed_by_absent_parent(person, period)
        if not np.any(claimed):
            return level
        # 42 CFR 435.603(i): a child over the limit with the family at home
        # still qualifies if the claiming return's income is below the poverty
        # guideline (26 CFR 1.36B-1(e)). Only a parent who files claims them.
        files = ~person("medicaid_uses_non_filer_rules", period)
        filer_level = where(files, level, np.inf)
        claimant_level = where(
            person("medicaid_has_known_claiming_tax_unit", period),
            medicaid_claiming_tax_unit_value(person, period, filer_level),
            person.tax_unit.max(
                where(person("is_tax_unit_head", period), filer_level, 0)
            ),
        )
        return where(claimed & (claimant_level < 1), min_(level, claimant_level), level)


def _round_up_to_dollar(amount):
    """Round an amount up to a whole dollar, keeping any fraction of a cent.

    An amount within a hundredth of a cent of a whole dollar is that dollar, so
    floating-point noise cannot add or drop one.
    """
    amount = np.asarray(amount, dtype=np.float64)
    nearest = np.rint(amount)
    is_whole = np.isclose(amount, nearest, rtol=0, atol=0.0001)
    return where(is_whole, nearest, np.ceil(amount))


def _entered(person, name, period):
    """Identify supplied rows, excluding the zeros Core fills in for others."""
    sim = person.simulation
    if not has_input_for_period(sim, name, period):
        return None
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people", {})
    if not people:
        # A whole-array input has no omitted rows.
        return person.filled_array(True)
    entered = []
    for row in people.values():
        value = row.get(name)
        if isinstance(value, dict):
            value = value.get(str(period), value.get(period.start.year))
        entered.append(value is not None)
    # A later set_input can supply a full array outside the original situation.
    return (
        np.resize(entered, person.count) if any(entered) else person.filled_array(True)
    )


def medicaid_income_eligible(
    person,
    period,
    parameters,
    income_limit,
    *,
    florida_category=None,
    chip=False,
    unrounded=None,
):
    """Compare income with the inclusive monthly Medicaid or CHIP ceiling.

    With ``chip``, the test uses the CHIP household size and income level,
    which follow the state's CHIP election for a pregnant household member
    (42 CFR 457.315(a), plan page CS15).

    People marked in ``unrounded`` get the percentage of the annual guideline
    to the cent, without the round-up to a whole monthly dollar.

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
    and other direct consumers of medicaid_income_level (state programs and
    most CHIP premiums) are unchanged and compare the raw ratio against their
    limits; a follow-up issue tracks them. The Basic Health Program compares
    the raw ratio in Minnesota, and elsewhere only if it can't tell the income
    of the tax family.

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

    Ohio instead publishes the limit and the five-point disregard as two
    whole-dollar amounts, each rounded up. Where
    ``gov.hhs.medicaid.income.rounds_disregard_separately`` is true, this
    function rounds the two parts up separately and adds them. For example,
    Ohio's 156% limit for a household of 2 in 2026 is $2,814 plus $91, or
    $2,905, while one round-up of 161% gives $2,904:
    https://dam.assets.ohio.gov/image/upload/benefits.ohio.gov/2026_Medicaid_Standards_Help_Sheet_09012026.pdf#page=1

    From 2022, California rounds the monthly guideline up before applying
    the percentage, then rounds the result up. Other states' percentage
    calculations round only the result. Florida's separate Medicaid schedule
    applies where available. California's ACWDL 26-01 Enclosure 1 gives $4,799
    per month for two people at 266% in 2026 ($21,640 / 12 rounds up to
    $1,804, then $1,804 x 2.66 = $4,798.64):
    https://www.dhcs.ca.gov/services/medi-cal-resources/medi-cal-eligibility-division/all-county-welfare-directors-medi-cal-eligibility-division-information-letters/2026-fpl-calculation-chart-monthly-values-enclosure-1/
    The state's charts set the 322% limit of its two CHIP programs, the Medi-Cal
    Access Program and the County Children's Health Initiative Program, in the
    same way: $5,809 for two people in 2026 ($1,804 x 3.22 = $5,808.88):
    https://www.coveredca.com/pdfs/FPL-chart.pdf#page=1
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
    state = person.household("state_code_str", period)
    rules = parameters(period).gov.hhs.medicaid.income
    rounds_guideline = rules.rounds_monthly_guideline_up[state].astype(bool)
    monthly_fpg = np.ceil(np.round(annual_fpg / MONTHS_IN_YEAR, 2))
    monthly_limit = where(rounds_guideline, monthly_fpg * income_limit, monthly_limit)
    if florida_category is not None:
        # Use the year-end schedule for this annual income test.
        florida = parameters(period.stop).gov.states.fl.dcf.medicaid.income_limits
        if florida.schedule_available:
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
    # income_limit includes the MAGI disregard. Hold the disregard apart where the
    # state rounds it separately, so each part gets its own ceiling.
    p = parameters(period).gov.hhs.medicaid
    rounds_separately = p.income.rounds_disregard_separately[
        person.household("state_code_str", period)
    ]
    separate_disregard = where(
        rounds_separately,
        annual_fpg * p.eligibility.categories.parent.fpl_disregard / MONTHS_IN_YEAR,
        0,
    )
    separately_rounded_limit = _round_up_to_dollar(
        monthly_limit - separate_disregard
    ) + _round_up_to_dollar(separate_disregard)
    # Stabilize the single amount at cent precision before ceiling it, so
    # floating-point noise cannot turn an exact whole dollar into an extra dollar.
    monthly_limit = where(
        rounds_separately,
        separately_rounded_limit,
        np.ceil(np.round(monthly_limit, 2)),
    )
    annual_limit = monthly_limit * MONTHS_IN_YEAR
    if unrounded is not None:
        # A limit of 4.05 stored in 32 bits is a cent too high for four people.
        rate = np.round(np.asarray(income_limit, dtype=np.float64), 4)
        annual_limit = where(unrounded, np.round(annual_fpg * rate, 2), annual_limit)
        monthly_limit = annual_limit / MONTHS_IN_YEAR
    ratio_limit = (annual_limit / annual_fpg).astype(income.dtype)
    entered = _entered(person, f"{program}_income_level", period)
    if chip:
        # CHIP inherits Medicaid's level only for an equal guideline size.
        medicaid_entry = _entered(person, "medicaid_income_level", period)
        if medicaid_entry is not None:
            same_size = household_size == person("medicaid_household_size", period)
            use_medicaid = same_size & medicaid_entry
            if entered is not None:
                use_medicaid &= ~entered
                income = where(
                    use_medicaid, person("medicaid_income_level", period), income
                )
                entered = entered | use_medicaid
            else:
                entered = use_medicaid
    reported = person("medicaid_current_monthly_household_income", period.this_year)
    if entered is not None and entered.all() and not (reported >= 0).any():
        return income <= ratio_limit

    stored = person("medicaid_household_income", period)
    dollars = (
        annual_income_in_cents(stored, period) / 100 if period.unit == MONTH else stored
    )
    supplied = _entered(person, "medicaid_household_income", period)
    # Next to a whole-dollar ceiling, storage can hide which side a sum is on.
    # Reuse the uncast sum there, to the whole cent, because the members'
    # stored amounts can each be off by a fraction of a cent.
    near_limit = np.abs(dollars - annual_limit) <= 0.02
    needs_sum = near_limit if supplied is None else ~supplied
    if needs_sum.any():
        calculated = calculated_medicaid_household_income(person, period, parameters)
        dollars = where(needs_sum, np.round(calculated, 2), dollars)

    # The last eligible cent and the next can share a stored ratio. Compare
    # dollars unless a level was supplied or differs at its own precision.
    different = income != (stored / annual_fpg).astype(income.dtype)
    # A missing row in a partly entered level array is a placeholder zero.
    use_level = different if entered is None else entered | (different & (income != 0))
    annual_test = where(use_level, income <= ratio_limit, dollars <= annual_limit)
    # Territories with a placeholder zero guideline retain the annual test.
    has_reported = (reported >= 0) & (annual_fpg > 0)
    if not has_reported.any():
        return annual_test

    # Before MAGI budgeting took effect, keep the existing test.
    threshold = rules.taxable_year_income_threshold
    if threshold == 0:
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
    # As in medicaid_income_level, a parent away from the child's home claims
    # the child only by filing a return. Without one the income at home counts.
    absent_claim = medicaid_claimed_by_absent_parent(person, period)
    if absent_claim.any():
        files = ~person("medicaid_uses_non_filer_rules", period)
        claimant_files = where(
            known_claim,
            medicaid_claiming_tax_unit_value(person, period, files) > 0,
            person.tax_unit.any(person("is_tax_unit_head", period) & files),
        )
        taxable_year_level = where(
            absent_claim & ~claimant_files,
            (dollars / annual_fpg).astype(taxable_year_level.dtype),
            taxable_year_level,
        )
    taxable_year_test = (
        (known_claim | ~claimed_elsewhere)
        & (taxable_year_level < threshold)
        & (taxable_year_level <= ratio_limit)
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
