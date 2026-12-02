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
    Uses the statewide standard from July 2022, including the October 2023
    DSS schedule for the household sizes it lists. Uses Region A for the
    earlier regional schedule.
    """

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.payment
        size = spm_unit("spm_unit_size", period.this_year)
        if not p.regional_in_effect:
            published_amount = p.published_statewide_benchmark.calc(size)
            payment_standard = spm_unit("ct_tfa_payment_standard", period)
            return where(published_amount > 0, published_amount, payment_standard)

        capped_size = min_(size, p.max_unit_size)
        return p.regional.region_a.amount[capped_size]
