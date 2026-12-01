from policyengine_us.model_api import *


class ga_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia TANF due to income"
    definition_period = MONTH
    # PDF pages 276, 279-280, 447
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=276"
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        gross_income = add(
            spm_unit,
            period,
            ["ga_tanf_gross_earned_income", "ga_tanf_gross_unearned_income"],
        )
        gross_income_ceiling = spm_unit("ga_tanf_gross_income_ceiling", period)
        passes_gross_test = gross_income <= gross_income_ceiling

        passes_trial = spm_unit("ga_tanf_passes_trial_budget", period)
        countable_income = spm_unit("ga_tanf_countable_income", period)
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        passes_net_test = countable_income < standard_of_need

        return passes_gross_test & passes_trial & passes_net_test
