from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._co_denver_property_tax_relief_scaled_amount import (
    co_denver_property_tax_relief_has_elderly_or_disabled,
    co_denver_property_tax_relief_household_income,
)


class co_denver_property_tax_relief_renter_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for the renter Denver Property Tax Relief"
    defined_for = "in_denver"
    definition_period = YEAR
    reference = "https://library.municode.com/co/denver/codes/code_of_ordinances?nodeId=TITIIREMUCO_CH53TAMIRE_ARTXIREPRTAASELLCOPROWTE_S53-492DE"  # 53-495 (e)

    def formula(spm_unit, period, parameters):
        pays_rent = add(spm_unit, period, ["rent"]) > 0
        has_elderly_or_disabled = spm_unit("has_co_denver_dhs_elderly_disabled", period)
        renters_with_elderly_or_disabled = has_elderly_or_disabled & pays_rent

        income = spm_unit("co_denver_property_tax_relief_income", period)
        renter_income_limit = spm_unit(
            "co_denver_property_tax_relief_renter_income_limit", period
        )

        renter_income_eligible = income <= renter_income_limit

        return renters_with_elderly_or_disabled & renter_income_eligible

    def formula_2025(spm_unit, period, parameters):
        pays_rent = add(spm_unit, period, ["rent"]) > 0
        person = spm_unit.members
        renter_payer = person("rent", period) > 0
        has_elderly_or_disabled = co_denver_property_tax_relief_has_elderly_or_disabled(
            spm_unit, period, renter_payer
        )
        renters_with_elderly_or_disabled = has_elderly_or_disabled & pays_rent

        income = co_denver_property_tax_relief_household_income(spm_unit, period)
        renter_income_limit = spm_unit(
            "co_denver_property_tax_relief_renter_income_limit", period
        )
        renter_income_eligible = income <= renter_income_limit

        return renters_with_elderly_or_disabled & renter_income_eligible
