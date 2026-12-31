from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ktap.income.ky_ktap_attributed_income import (
    attributed_income,
)


class ky_ktap_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kentucky K-TAP countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        # Sections 9-10, PDF pages 12-14
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=12",
        # PDF pages 12-13
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=12",
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        gross = spm_unit("ky_ktap_gross_unearned_income", period)
        attributed = attributed_income(spm_unit, period, parameters)
        return max_(np.floor(gross + 0.5), 0) + np.floor(attributed + 0.5)
