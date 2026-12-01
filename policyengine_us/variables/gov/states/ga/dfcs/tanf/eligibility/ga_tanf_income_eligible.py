from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._spouse_allocation import (
    spousal_allocation,
)


class ga_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia TANF due to income"
    definition_period = MONTH
    # PDF pages 276, 279-280, 447
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28-.13",
        "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=276",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        earned = person("ga_tanf_gross_earned_income", period)
        unearned = person("ga_tanf_gross_unearned_income", period)
        allocation = spousal_allocation(spm_unit, period, parameters, earned, unearned)
        gross_income = spm_unit.sum(earned) + spm_unit.sum(unearned) - allocation
        gross_income_ceiling = spm_unit("ga_tanf_gross_income_ceiling", period)
        # Compare cents to account for Core’s floating-point dollar storage.
        passes_gross_test = np.rint(gross_income * 100) < np.rint(
            gross_income_ceiling * 100
        )

        passes_trial = spm_unit("ga_tanf_passes_trial_budget", period)
        countable_income = spm_unit("ga_tanf_countable_income", period)
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        passes_net_test = countable_income < standard_of_need

        return passes_gross_test & passes_trial & passes_net_test
