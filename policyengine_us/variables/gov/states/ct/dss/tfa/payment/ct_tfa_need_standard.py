from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.dss.tfa.income._income import (
    ANNUAL_CENTS,
    guideline,
    threshold,
)


class ct_tfa_need_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Connecticut Temporary Family Assistance (TFA) standard of need"
    unit = USD
    definition_period = MONTH
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10"
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.payment
        # UPM 8562.15(A)(6), p. 3, distinguishes regional need from payment.
        # For months without a verified need table, retain the existing fractional
        # proxy. The statewide rate itself only takes legal effect in July 2022.
        if p.regional_in_effect:
            rate = parameters(
                "2022-07-01"
            ).gov.states.ct.dss.tfa.payment.need_standard_rate
        else:
            rate = p.need_standard_rate
        line = threshold(guideline(spm_unit, period), rate, p.round_standards)
        return line / ANNUAL_CENTS
