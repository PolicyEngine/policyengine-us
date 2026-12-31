from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.dss.tfa.income._income import (
    ANNUAL_CENTS,
    unearned,
)


class ct_tfa_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Connecticut Temporary Family Assistance (TFA) countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10"
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        return unearned(spm_unit, period, parameters) / ANNUAL_CENTS
