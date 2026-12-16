from policyengine_us.model_api import *


class ky_ktap_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kentucky K-TAP countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/titles/921/002/016/"
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        return max_(spm_unit("ky_ktap_gross_unearned_income", period), 0)
