from policyengine_us.model_api import *


# Only these housing sources identify the person paying the expense.
PERSON_HOUSING_COSTS = ("rent", "real_estate_taxes")


class head_start_housing_cost(Variable):
    value_type = float
    entity = SPMUnit
    label = "Head Start housing costs"
    unit = USD
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-45/section-1305.2"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.hhs.head_start.housing_cost_adjustment
        person = spm_unit.members
        outside = person("is_outside_head_start_family", period)
        cost = 0
        for source in p.housing_cost_sources:
            if source in PERSON_HOUSING_COSTS:
                cost += spm_unit.sum(where(outside, 0, person(source, period)))
            else:
                # An SPM unit total has no payer to exclude.
                cost += spm_unit(source, period)
        return cost
