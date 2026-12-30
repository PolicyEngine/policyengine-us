from policyengine_us.model_api import *


class dc_power_standard_payment(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC POWER standard payment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)(3)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("dc_tanf_standard_payment", period)

    def formula_2016_10_01(spm_unit, period, parameters):
        size = spm_unit("dc_power_assistance_unit_size", period)
        tanf_size = spm_unit("dc_tanf_assistance_unit_size", period)
        p = parameters(period).gov.states.dc.dhs.tanf.standard_payment
        return where(
            size == tanf_size,
            spm_unit("dc_tanf_standard_payment", period),
            p.amount[min_(size, p.max_unit_size)],
        )
