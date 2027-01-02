from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
)


def child_premium_income_level(tax_unit, period, parameters):
    """Use each child's Medicaid household under 42 CFR 435.603(f)."""
    person = tax_unit.members
    # Preserve explicit premium tier inputs only on the returns that supply them.
    name = "tax_unit_medicaid_income_level"
    entered = tax_unit.project(reported(tax_unit, name, period))
    size = person("medicaid_household_size", period)
    if entered.any():
        return_size = tax_unit("tax_unit_size", period) + add(
            tax_unit, period, ["current_pregnancies"]
        )
        different_size = size != tax_unit.project(return_size)
        two_parents = (
            person.household.sum(person("own_children_in_household", period) > 0) >= 2
        )
        entered = entered & ~(
            (household_has_parent_ids(person, period) | two_parents) & different_size
        )
        if entered.all():
            return person.tax_unit(name, period)

    # Compare whole cents before a stored float32 ratio can hide a one-cent
    # difference at a premium threshold.
    income = person("medicaid_household_income", period).astype(np.float64)
    group = person.household("state_group_str", period)
    level = np.rint(income * 100) / (100 * fpg(size, group, period, parameters))
    if entered.any():
        level = where(
            entered,
            np.round(person.tax_unit(name, period).astype(np.float64), 6),
            level,
        )
    return level


def modeled_enrollment(person, period):
    takes_up = person("takes_up_chip_if_eligible", period)
    # A person whose Marketplace coverage got advance premium tax credit
    # payments was found not eligible for CHIP by the Exchange (45 CFR
    # 155.305(f)(1)(ii)(B)) and is enrolled in that plan instead.
    marketplace_with_advance_payments = person(
        "aca_advance_ptc_paid_on_eligible_estimate", period
    )
    return takes_up & ~marketplace_with_advance_payments


def _entered(person, name, year):
    """An array supplied after the household was built answers for everyone."""
    writes = getattr(person.simulation.get_holder(name), "_ltss_set_inputs", None) or ()
    return reported(person, name, year) | any(when == year for _, when in writes)


def eligible_for_chip(person, year):
    """Keep each person's own eligibility when Core fills blanks in input arrays."""
    eligible = person("is_chip_eligible", year)
    category_entered = has_input_for_period(person.simulation, "chip_category", year)
    if not category_entered and not has_input_for_period(
        person.simulation, "is_chip_eligible", year
    ):
        return eligible
    category = person("chip_category", year)
    qualifies = category != category.possible_values.NONE
    if category_entered:
        qualifies = where(
            _entered(person, "chip_category", year),
            qualifies,
            person("is_chip_eligible_child", year)
            | person("ca_cchip_eligible", year)
            | person("is_chip_eligible_standard_pregnant_person", year)
            | person("is_chip_fcep_eligible_person", year),
        )
    return where(_entered(person, "is_chip_eligible", year), eligible, qualifies)


def enrolled_in_chip(person, year):
    """Use entered enrollment first and model it for everyone else."""
    enrolled = person("chip_enrolled", year)
    names = ("chip_enrolled", "is_chip_eligible", "chip_category")
    if not any(has_input_for_period(person.simulation, name, year) for name in names):
        return enrolled
    entered = _entered(person, "chip_enrolled", year)
    if entered.all():
        return enrolled
    modeled = eligible_for_chip(person, year) & modeled_enrollment(person, year)
    return where(entered, enrolled, modeled)


def switched_child(person, year, parameters):
    """Honor explicit CHIP enrollment after Marketplace coverage at interview."""
    if not has_input_for_period(person.simulation, "chip_enrolled", year):
        return person.filled_array(False, dtype=bool)
    return (
        _entered(person, "chip_enrolled", year)
        & person("chip_enrolled", year)
        & person("has_marketplace_health_coverage_at_interview", year)
        & (person("age", year) < parameters(year).gov.hhs.chip.child.max_age)
        & person("is_chip_immigration_status_eligible", year)
        & ~person("is_medicaid_eligible", year)
    )


class chip_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "CHIP enrolled"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/chapter-7/subchapter-XXI",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
    )
    defined_for = "is_chip_eligible"

    def formula(person, period, parameters):
        return modeled_enrollment(person, period)
