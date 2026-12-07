from policyengine_us.model_api import *


class co_denver_property_tax_relief_renter_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Denver Property Tax Relief renter income limit"
    definition_period = YEAR
    # D.R.M.C. 53-495(e), in Chapter 53, Article XI.
    reference = "https://library.municode.com/co/denver/codes/code_of_ordinances?nodeId=TITIIREMUCO_CH53TAMIRE_ARTXIREPRTAASELLCOPROWTE"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        ami = spm_unit.household("ami", period)
        moderate_factor = spm_unit("hud_moderate_income_factor", period)
        size = spm_unit("spm_unit_size", period)
        return ami * moderate_factor * p.ami_rate.renter.calc(size)
