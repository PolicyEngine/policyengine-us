from policyengine_us.model_api import *


class dc_gac_gross_self_employment_receipts(Variable):
    value_type = float
    entity = Person
    label = "DC GAC child's monthly self-employment receipts before expenses"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(4)"
    unit = USD
    documentation = (
        "Uses nonnegative modeled business income when gross receipts are unavailable."
    )
    defined_for = "dc_gac_eligible_child"

    def formula(person, period, parameters):
        return max_(person("self_employment_income", period), 0) + max_(
            person("sstb_self_employment_income", period), 0
        )
