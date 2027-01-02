from policyengine_us.model_api import *


class pa_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Pennsylvania TANF countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/055/chapter183/chap183toc.html"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        included = ~person("pa_tanf_excluded_relative", period)
        unearned = person("pa_tanf_gross_unearned_income", period)
        return spm_unit("pa_tanf_countable_earned_income", period) + spm_unit.sum(
            included * unearned
        )
