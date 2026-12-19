from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.income_limits import (
    lookup_sized_income_limit,
)


class co_denver_property_tax_relief_renter_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Denver Property Tax Relief renter income limit"
    definition_period = YEAR
    # D.R.M.C. 53-495(e).
    reference = (
        "https://library.municode.com/co/denver/codes/code_of_ordinances?nodeId=TITIIREMUCO_CH53TAMIRE_ARTXIREPRTAASELLCOPROWTE_S53-495ELASPA",
        "https://www.denvergov.org/Government/Agencies-Departments-Offices/Agencies-Departments-Offices-Directory/Department-of-Housing-Stability/Resident-Resources/Property-Tax-Relief",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        ami = spm_unit.household("ami", period)
        moderate_factor = spm_unit("hud_moderate_income_factor", period)
        size = spm_unit("spm_unit_size", period)
        return ami * moderate_factor * p.ami_rate.renter.calc(size)

    def formula_2025(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        size = max_(spm_unit("spm_unit_size", period), spm_unit.household.nb_persons())
        # Denver publishes HUD's adjusted 30% limits for Denver County.
        denver_fips = np.full(size.shape, "08031")
        limit = lookup_sized_income_limit(
            denver_fips, size, period.start.year, "extremely_low_income"
        )
        return limit * (p.ami_rate.renter.calc(size) / 0.3)
