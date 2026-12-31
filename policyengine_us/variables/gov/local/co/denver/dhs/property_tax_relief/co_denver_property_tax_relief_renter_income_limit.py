from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.income_limits import (
    lookup_sized_income_limit,
)
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._constants import (
    DENVER_COUNTY_FIPS,
    denver_median_income,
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
        if period.start.year == 2023:
            size = spm_unit("spm_unit_size", period)
            denver_fips = np.full(size.shape, DENVER_COUNTY_FIPS)
            limit = lookup_sized_income_limit(
                denver_fips, where(size > 8, 4, size), 2023, "extremely_low_income"
            )
            # Beyond HUD's table, apply 24 CFR 81.17 to the four-person limit.
            increment = parameters(
                period
            ).gov.hud.ami_limit.per_person_exceeding_4.MODERATE
            limit = where(size > 8, limit * (1 + (size - 4) * increment), limit)
            scaled_limit = limit * (
                p.ami_rate.renter.calc(size) / p.hud_ami_share.renter
            )
            # Denver printed a separate dollar limit for a single renter.
            return where(size == 1, p.single_renter_income_limit, scaled_limit)
        ami = denver_median_income(spm_unit, period)
        moderate_factor = spm_unit("hud_moderate_income_factor", period)
        size = spm_unit("spm_unit_size", period)
        return ami * moderate_factor * p.ami_rate.renter.calc(size)

    def formula_2025(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        size = spm_unit("spm_unit_size", period)
        denver_fips = np.full(size.shape, DENVER_COUNTY_FIPS)
        limit = lookup_sized_income_limit(
            denver_fips, size, period.start.year, "extremely_low_income"
        )
        return limit * (p.ami_rate.renter.calc(size) / p.hud_ami_share.renter)
