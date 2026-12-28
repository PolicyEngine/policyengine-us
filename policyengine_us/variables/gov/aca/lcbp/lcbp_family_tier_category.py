from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_category import (
    FamilyTierCategory,
    family_tier_category,
    marketplace_family_tier_members,
)


class lcbp_family_tier_category(Variable):
    value_type = Enum
    entity = TaxUnit
    possible_values = FamilyTierCategory
    default_value = FamilyTierCategory.INDIVIDUAL_AGE_RATED
    definition_period = MONTH
    label = "ACA bronze family tier category for premium calculation"
    defined_for = "slcsp_family_tier_applies"
    documentation = (
        "The bronze plan covers the same enrollees as the benchmark silver "
        "plan, so this classifies them as slcsp_family_tier_category does."
    )

    def formula(tax_unit, period, parameters):
        enrolled, child = marketplace_family_tier_members(
            tax_unit.members, period, parameters
        )
        return family_tier_category(tax_unit, period, parameters, enrolled, child)
