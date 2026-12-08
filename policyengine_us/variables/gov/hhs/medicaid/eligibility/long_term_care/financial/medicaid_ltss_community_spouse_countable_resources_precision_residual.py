from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_countable_resources_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS community spouse countable resources precision residual"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal double-float residual corresponding to "
        "medicaid_ltss_community_spouse_countable_resources, derived from the "
        "represented or external community spouse's resource residual unless "
        "populated directly when medicaid_ltss_community_spouse_countable_resources "
        "is overridden."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        own_res = person(
            "medicaid_ltss_individual_countable_resources_precision_residual",
            period,
        )
        spouse_res = person.marital_unit.sum(own_res) - own_res
        has_spouse = person("medicaid_ltss_has_community_spouse", period)
        represented_spouse = person.marital_unit.nb_persons() == 2
        external_spouse_res = person(
            "medicaid_ltss_non_delaware_community_spouse_countable_resources_precision_residual",
            period,
        )
        res = where(
            represented_spouse,
            spouse_res,
            where(state == state.possible_values.DE, 0, external_spouse_res),
        )
        return where(has_spouse, res, 0)
