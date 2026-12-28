from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    in_ptc_coverage_family,
)
from policyengine_us.variables.gov.aca.slspc.is_aca_family_tier_dependent_child import (
    family_tier_child_condition_for_enrollee,
)
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_category import (
    FamilyTierCategory,
    coverage_family_tier_enrollees,
    family_tier_category,
)


def coverage_family_tier_members(person, period, parameters):
    """Enrollees and child classification aca_ptc_slcsp prices the coverage
    family's tier over: the Marketplace enrollees whose premiums the premium
    tax credit counts, selected by coverage_family_tier_enrollees."""
    member = in_ptc_coverage_family(person, period.this_year)
    covered = member & coverage_family_tier_enrollees(person, period)
    child = family_tier_child_condition_for_enrollee(person, period, parameters)
    return covered, child


class aca_ptc_slcsp_family_tier_category(Variable):
    value_type = Enum
    entity = TaxUnit
    possible_values = FamilyTierCategory
    default_value = FamilyTierCategory.INDIVIDUAL_AGE_RATED
    definition_period = MONTH
    label = "ACA family tier category for the premium tax credit coverage family"
    defined_for = "slcsp_family_tier_applies"
    reference = "https://www.law.cornell.edu/cfr/text/26/1.36B-3#f"
    documentation = (
        "The family tier (New York and Vermont) of the coverage family's "
        "benchmark plan: slcsp_family_tier_category counted over the "
        "enrollees whose tier aca_ptc_slcsp prices, the Marketplace "
        "enrollees in the premium tax credit tax family, so an enrollee who "
        "can be claimed on another return does not move the tier. In Vermont "
        "a supplied pays_aca_premium selects the enrollees, as it does for "
        "slcsp."
    )

    def formula(tax_unit, period, parameters):
        covered, child = coverage_family_tier_members(
            tax_unit.members, period, parameters
        )
        return family_tier_category(tax_unit, period, parameters, covered, child)
