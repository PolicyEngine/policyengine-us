from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.aca.eligibility.is_aca_marketplace_enrollee import (
    annual_marketplace_enrollment,
)


def marketplace_window(tax_unit, year):
    """Return the common number of months and the last pre-expansion month."""
    person = tax_unit.members
    months = person("aca_marketplace_months_before_basic_health_program", year)
    participating = months > 0
    if not participating.any():
        return None
    shortest = tax_unit.min(where(participating, months, MONTHS_IN_YEAR))
    count = where(tax_unit.any(participating), shortest, 0)
    expanded = person("basic_health_program_eligible_months", year)
    last = MONTHS_IN_YEAR - tax_unit.max(where(participating, expanded, 0))
    return count, last


class aca_marketplace_months_before_basic_health_program(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    unit = "month"
    label = "Marketplace months before Basic Health Program expansion"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#c-2",
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(2)(v)",
        "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)",
        "https://healthweb-back.health.ny.gov/press/releases/2024/2024-04-01_affordable_health_insurance.htm",
    )
    documentation = (
        "New York raised its Essential Plan ceiling from 200% to 250% of the "
        "poverty guideline on April 1, 2024. People qualifying only under the "
        "higher ceiling can receive the credit for January through March. "
        "Other coverage reduces the months counted here. A zero premium "
        "also gives no credit. Returns with an annual enrollee, including "
        "one receiving advance payments, keep their earlier result because "
        "the payment end date is unknown. The model applies the higher "
        "ceiling throughout 2026 despite the July waiver termination."
    )

    def formula(person, period, parameters):
        none = np.zeros(person.count, dtype=int)
        if period.start.year < FIRST_MODELED_YEAR or has_input_for_period(
            person.simulation, "pays_aca_premium", period
        ):
            return none
        sources = parameters(period).gov.aca.ineligible_coverage
        bhp = "is_basic_health_program_eligible"
        if bhp not in sources:
            return none
        start = parameters(period).gov.hhs.basic_health_program.eligibility
        end = parameters(
            period.get_subperiods(MONTH)[-1]
        ).gov.hhs.basic_health_program.eligibility
        if start.expanded_income_limit_states == end.expanded_income_limit_states:
            return none

        months = person("basic_health_program_eligible_months", period)
        partial = (months > 0) & (months < MONTHS_IN_YEAR)
        if not partial.any():
            return none
        enrolled, eligible = annual_marketplace_enrollment(person, period, parameters)
        continuing = person.tax_unit.any(enrolled)
        other = add(person, period, [source for source in sources if source != bhp])
        qualifies = (
            partial
            & eligible
            & ~continuing
            & ~person("aca_advance_ptc_paid_on_eligible_estimate", period)
            & (other == 0)
        )
        # Without dates, all family Medicaid months could come first.
        medicaid = where(
            person("medicaid_part_year_family_coverage", period),
            person("medicaid_transitional_coverage_months", period),
            0,
        )
        return where(qualifies, max_(0, MONTHS_IN_YEAR - months - medicaid), 0)
