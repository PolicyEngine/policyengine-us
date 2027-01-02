from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income import (
    calculated_medicaid_household_income,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)

# A reported return total sets the income level for that return.
RETURN_TOTALS = (
    "tax_unit_medicaid_income_level",
    "medicaid_magi",
    "adjusted_gross_income",
    "tax_unit_size",
)
# Section 2510(9) caps subsidized premiums at three children's payments.
CHILDREN_IN_FAMILY_MAXIMUM = 3


def premium_income_level(tax_unit, period, parameters, charged):
    """Select the child's Medicaid household level or the return's level."""
    person = tax_unit.members
    level = person("chip_income_level", period)
    # When another family supplies a level, Core can fill missing rows with zero.
    missing = charged & (level == 0)
    if missing.any():
        income = calculated_medicaid_household_income(person, period, parameters)
        guideline = fpg(
            person("chip_household_size", period),
            person.household("state_group_str", period),
            period,
            parameters,
        )
        level = where(missing, (income / guideline).astype(level.dtype), level)

    entered = np.zeros(tax_unit.count, dtype=bool)
    for name in RETURN_TOTALS:
        entered |= reported(tax_unit, name, period)
    linked = has_parent_ids(person, period)
    # Child counts alone cannot identify a second parent.
    presumed = (
        person("medicaid_tax_dependent_exception_living_with_both_parents", period)
        & ~linked
    )
    # A linked child's household leaves out a sibling without parent IDs.
    child = person("medicaid_non_filer_child_age_eligible", period)
    partial = person.tax_unit.any(child & linked) & person.tax_unit.any(child & ~linked)
    # Keep return levels where separate caps could exceed the family maximum.
    at_home = person.household.sum(charged)
    split = (at_home > CHILDREN_IN_FAMILY_MAXIMUM) & (
        at_home > person.tax_unit.sum(charged)
    )
    use_return = tax_unit.project(entered) | presumed | partial | split | (level == 0)
    return_level = person.tax_unit("tax_unit_medicaid_income_level", period)
    return where(use_return, return_level, level)


class ny_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York Child Health Plus monthly premium"
    unit = USD
    documentation = (
        "Monthly New York Child Health Plus (separate CHIP) premium paid by "
        "the tax unit. American Indian and Alaska Native children pay nothing. "
        "Each other enrolled child pays according to the income of "
        "the child's own Medicaid household as a fraction of the federal "
        "poverty line. The return's income decides where the entries leave "
        "that household open: with an entered return total, with parent IDs "
        "for only some of the children, or with more than three paying "
        "children on two returns. "
        "Each group includes its upper percent. Subsidized "
        "premiums are capped at three children. Families above 400 "
        "percent FPL pay an uncapped statewide average full plan premium, "
        "because the actual premium varies by health plan. Defined monthly "
        "because schedule changes take effect mid-year, most recently the "
        "October 2022 restructuring under SPA NY-22-0033."
    )
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.health.ny.gov/health_care/child_health_plus/eligibility_and_cost.htm",
        "https://www.nysenate.gov/legislation/laws/PBH/2510",
        "https://www.ecfr.gov/current/title-42/section-457.315",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        # Enrollment and income are annual. Prices changed midyear in 2022.
        year = period.this_year
        person = tax_unit.members
        # Core fills missing enrollment rows with false after any explicit
        # entry. Apply the usual enrollment inputs to those missing rows.
        takes_up = person("takes_up_chip_if_eligible", year) & ~person(
            "aca_advance_ptc_paid_on_eligible_estimate", year
        )
        entered = reported(person, "chip_enrolled", year)
        enrolled = takes_up
        if entered.any():
            enrolled = where(entered, person("chip_enrolled", year), takes_up)
        # 42 CFR 457.535 bars premiums for American Indian and Alaska Native
        # children, whatever the family's income.
        exempt = person("is_american_indian_or_alaska_native_for_chip", year)
        charged = person("is_chip_eligible_child", year) & enrolled & ~exempt
        level = premium_income_level(tax_unit, year, parameters, charged)
        p = parameters(period).gov.states.ny.hhs.chip.premium

        def monthly_amount(scale):
            # Compare at the stored precision. Only the first paid threshold
            # starts a group at equality. Later thresholds end the prior group.
            steps = np.asarray(scale.thresholds, dtype=level.dtype)
            amounts = np.asarray([0, *scale.amounts], dtype=float)
            group = np.searchsorted(steps, level) + np.isin(level, steps[1:2])
            # The full-price cap can be infinite.
            return where(charged, amounts[group], 0)

        return min_(
            tax_unit.sum(monthly_amount(p.per_child)),
            tax_unit.max(monthly_amount(p.family_cap)),
        )
