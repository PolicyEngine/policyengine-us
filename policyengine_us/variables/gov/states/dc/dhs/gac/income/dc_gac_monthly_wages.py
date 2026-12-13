from policyengine_us.model_api import *


class dc_gac_monthly_wages(Variable):
    value_type = float
    entity = Person
    label = "DC GAC child's monthly wages"
    definition_period = MONTH
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05#(3)"
    unit = USD
    documentation = "Supply actual monthly wages when annual employment income does not reflect the month's pay."
    defined_for = "dc_gac_eligible_child"

    def formula(person, period, parameters):
        return max_(person("employment_income", period), 0)

    def formula_2001_01_01(person, period, parameters):
        business_income = add(
            person, period, ["self_employment_income", "sstb_self_employment_income"]
        )
        return max_(person("dc_tanf_gross_earned_income", period) - business_income, 0)
