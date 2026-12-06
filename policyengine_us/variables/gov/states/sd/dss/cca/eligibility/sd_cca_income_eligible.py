from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.sd.dss.cca.income.sd_cca_countable_income import (
    income_before_earned_income_disregard,
)


def income_within_limit(spm_unit, period, p, annual_smi):
    annual_fpg = spm_unit("sd_cca_fpg", period).astype(np.float64)
    annual_smi_limit = annual_smi * p.smi_limit
    annual_initial_limit = min_(annual_fpg * p.fpl_limit, annual_smi_limit)
    enrolled = spm_unit("is_sd_cca_enrolled", period)
    at_redetermination = spm_unit("sd_cca_at_redetermination", period)
    continuing = enrolled | at_redetermination
    annual_limit = where(continuing, annual_smi_limit, annual_initial_limit)
    income, _ = income_before_earned_income_disregard(spm_unit, period, p)
    # Match Core's conversion of annual income, which stores the annual
    # amount as float32 before dividing. The annual cutoff includes equality.
    monthly_limit = annual_limit.astype(np.float32) / MONTHS_IN_YEAR
    return income <= monthly_limit


class sd_cca_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota CCA income eligible"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Rules/Rule/67:47:01:05.html?all=true",
        # PDF pages 16 and 52.
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=16",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.income
        annual_smi = spm_unit("hhs_smi", period.this_year).astype(np.float64)
        return income_within_limit(spm_unit, period, p, annual_smi)

    def formula_2025_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.income
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi = smi(size, state, period, parameters)
        return income_within_limit(spm_unit, period, p, annual_smi)
