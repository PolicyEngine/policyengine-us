from policyengine_us.model_api import *


class dc_gac_standard_payment(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC General Assistance for Children (GAC) standard payment"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52",
        "https://dcregs.dc.gov/Common/DCMR/RuleDetail.aspx?RuleId=R0052462",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        unit_size = spm_unit("dc_gac_assistance_unit_size", period)
        p = parameters(period).gov.states.dc.dhs.tanf.standard_payment
        capped_unit_size = min_(unit_size, p.max_unit_size)
        return p.amount[capped_unit_size]

    def formula_2022_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.dhs
        size = spm_unit("dc_gac_assistance_unit_size", period)
        capped_size = min_(size, p.tanf.standard_payment.max_unit_size)
        return np.asarray(p.gac.fy2023_payment_level)[capped_size]

    formula_2024_10_01 = formula
