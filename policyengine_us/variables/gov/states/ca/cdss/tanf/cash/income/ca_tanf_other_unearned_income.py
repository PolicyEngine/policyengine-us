from policyengine_us.model_api import *


class ca_tanf_other_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs other unearned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    # PDF pages 11-12,17,39
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=11"

    adds = "gov.states.ca.cdss.tanf.cash.income.sources.other_unearned"
