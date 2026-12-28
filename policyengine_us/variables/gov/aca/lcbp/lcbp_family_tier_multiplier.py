from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_category import (
    marketplace_family_tier_members,
)
from policyengine_us.variables.gov.aca.slspc.slcsp_family_tier_multiplier import (
    family_tier_multiplier,
)


class lcbp_family_tier_multiplier(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA bronze family tier multiplier for premium calculation"
    unit = "/1"
    definition_period = MONTH
    defined_for = "slcsp_family_tier_applies"
    documentation = (
        "Counts the enrollees that lcbp_family_tier_category classifies, as "
        "slcsp_family_tier_multiplier does. For 2014, New York extended "
        "dependents use the ordinary child tier without the Age 29 factor, "
        "which the model backdates only to 2015."
    )

    def formula(tax_unit, period, parameters):
        family_category = tax_unit("lcbp_family_tier_category", period)
        enrolled, child = marketplace_family_tier_members(
            tax_unit.members, period, parameters
        )
        return family_tier_multiplier(
            tax_unit, period, parameters, family_category, enrolled, child
        )
