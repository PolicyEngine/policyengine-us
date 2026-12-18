from policyengine_us.model_api import *


class az_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.hhs.tanf.cash.income.sources
        if getattr(sources, "unearned", None) is None:
            # R6-12-501 counts available unearned income.
            sources = parameters("2010-07-01").gov.hhs.tanf.cash.income.sources
            unearned = add(spm_unit, period, sources.unearned)
        else:
            unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        return spm_unit("az_tanf_countable_earned_income", period) + unearned
