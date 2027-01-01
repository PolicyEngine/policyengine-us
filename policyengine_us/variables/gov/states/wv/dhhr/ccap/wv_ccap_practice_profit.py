from policyengine_us.model_api import *


class wv_ccap_practice_profit(Variable):
    value_type = float
    entity = Person
    label = "West Virginia CCAP countable profit from a specified service business"
    documentation = "A loss from a specified service business counts as zero."
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.WV
    # West Virginia Child Care Subsidy Policies and Procedures Manual §4.3.7
    reference = "https://bfa.wv.gov/media/6766/download?inline#page=43"

    def formula(person, period, parameters):
        return max_(person("sstb_self_employment_income", period), 0)
