from policyengine_us.model_api import *


class mt_tanf_gross_income_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = (
        "Montana Temporary Assistance for Needy Families (TANF) gross income standard"
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=37.78.420",
        "https://dphhs.mt.gov/hcsd/TANF",
        "https://dphhs.mt.gov/assets/hcsd/TANF/TANFStatePlan.pdf#page=10",
        # PDF pages 1-2
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF001.pdf#page=1",
    )

    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mt.dhs.tanf.income_standards

        net_income_standard = spm_unit("mt_tanf_net_income_standard", period)
        return net_income_standard * p.net_to_gross_rate

    def formula_2023_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.mt.dhs.tanf
        size = spm_unit("mt_tanf_assistance_unit_size", period)
        table = p.income_standards.cash_standards_table
        return where(size > 0, table.gross[clip(size, 1, p.max_unit_size)], 0)
