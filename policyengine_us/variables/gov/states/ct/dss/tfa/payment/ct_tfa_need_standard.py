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
        # Without a dated regional need table retain the fractional proxy.
        line = threshold(
            guideline(spm_unit, period), p.need_standard_rate, p.round_standards
        )
        return line / ANNUAL_CENTS
