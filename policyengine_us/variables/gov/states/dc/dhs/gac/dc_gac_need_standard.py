from policyengine_us.model_api import *


class dc_gac_need_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC General Assistance for Children (GAC) standard of assistance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52#(c)",
        "https://dcregs.dc.gov/Common/NoticeDetail.aspx?NoticeId=N142377",
        "https://dcregs.dc.gov/Common/NoticeDetail.aspx?NoticeId=N145231",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        return spm_unit("dc_gac_standard_payment", period)

    def formula_2014_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.dc.dhs
        size = spm_unit("dc_gac_assistance_unit_size", period)
        capped_size = min_(size, p.tanf.standard_payment.max_unit_size)
        return np.asarray(p.gac.historical_need_standard)[capped_size]

    formula_2024_10_01 = formula
