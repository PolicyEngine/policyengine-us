from policyengine_us.model_api import *


class ct_tfa_max_benefit_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Connecticut TFA maximum benefit standard (CBPP convention)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=53",
        "https://www.cbpp.org/research/family-income-support/tanf-benefits-remain-low-despite-recent-increases-in-some-states",
    )
    defined_for = StateCode.CT
    documentation = """
    Returns the statewide payment standard from July 2022. For the
    earlier regional schedule, use Region A for cross-state comparisons.
    """

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.payment
        if not p.regional_in_effect:
            return spm_unit("ct_tfa_payment_standard", period)

        size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(size, p.max_unit_size)
        return p.regional.region_a.amount[capped_size]
