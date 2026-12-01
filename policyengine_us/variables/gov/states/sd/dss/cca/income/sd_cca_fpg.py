from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class sd_cca_fpg(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Annual federal poverty guideline used for South Dakota CCA this month"
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.SD
    reference = "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=16"

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_fpg", period.this_year)

    def formula_2026_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.income
        size = spm_unit("spm_unit_size", period.this_year)
        state_group = spm_unit.household("state_group_str", period.this_year)
        year_lag = period.start.month < p.fpg_update_month
        return fpg(size, state_group, period, parameters, year_lag=year_lag)
