from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hud.income_limits import (
    lookup_sized_income_limit,
)
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._constants import (
    DENVER_COUNTY_FIPS,
    denver_median_income,
)


class co_denver_property_tax_relief_homeowner_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Denver Property Tax Relief homeowner income limit"
    definition_period = YEAR
    # D.R.M.C. 53-495(d).
    reference = (
        "https://library.municode.com/co/denver/codes/code_of_ordinances?nodeId=TITIIREMUCO_CH53TAMIRE_ARTXIREPRTAASELLCOPROWTE_S53-495ELASPA",
        "https://www.denvergov.org/Government/Agencies-Departments-Offices/Agencies-Departments-Offices-Directory/Department-of-Housing-Stability/Resident-Resources/Property-Tax-Relief",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        if period.start.year == 2023:
            # The city printed these limits for one to six people.
            size = spm_unit("spm_unit_size", period)
            denver_fips = np.full(size.shape, DENVER_COUNTY_FIPS)
            limit = lookup_sized_income_limit(
                denver_fips, where(size > 8, 4, size), 2023, "very_low_income"
            )
            # HUD's table ends at eight people. Beyond it, 24 CFR 81.17 adds a
            # share of the four-person amount for each person above four.
            increment = parameters(
                period
            ).gov.hud.ami_limit.per_person_exceeding_4.MODERATE
            limit = where(size > 8, limit * (1 + (size - 4) * increment), limit)
            return np.rint(limit * (p.ami_rate.homeowner / p.hud_ami_share.homeowner))
        ami = denver_median_income(spm_unit, period)
        moderate_factor = spm_unit("hud_moderate_income_factor", period)
        return ami * moderate_factor * p.ami_rate.homeowner

    def formula_2025(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        size = spm_unit("spm_unit_size", period)
        denver_fips = np.full(size.shape, DENVER_COUNTY_FIPS)
        limit = lookup_sized_income_limit(
            denver_fips, size, period.start.year, "low_income"
        )
        return limit * (p.ami_rate.homeowner / p.hud_ami_share.homeowner)
