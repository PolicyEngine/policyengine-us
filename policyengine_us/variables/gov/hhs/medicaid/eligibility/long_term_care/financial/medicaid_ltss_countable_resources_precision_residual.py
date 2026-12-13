from policyengine_us.model_api import *


class medicaid_ltss_countable_resources_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable resources precision residual"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal double-float residual corresponding to "
        "medicaid_ltss_countable_resources, derived from "
        "medicaid_ltss_individual_countable_resources_precision_residual unless "
        "populated directly when medicaid_ltss_countable_resources is overridden."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"

    def formula_2026_01_01(person, period, parameters):
        own_res = person(
            "medicaid_ltss_individual_countable_resources_precision_residual",
            period,
        )
        return where(
            person("medicaid_ltss_assistance_unit_size", period) == 2,
            person.marital_unit.sum(own_res),
            own_res,
        )
