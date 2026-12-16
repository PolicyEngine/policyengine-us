from policyengine_us.model_api import *


class tx_mbi_pass_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In earnings set aside under an approved Plan to Achieve Self-Support"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-6100-income-eligibility-budget"
