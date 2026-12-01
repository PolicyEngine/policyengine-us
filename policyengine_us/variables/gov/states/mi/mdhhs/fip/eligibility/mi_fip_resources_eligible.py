from policyengine_us.model_api import *


class mi_fip_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Michigan FIP based on resources"
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/400.pdf",
        "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/State-Plans-and-Federal-Regulations/TANF_State_Plan_2023.pdf",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip

        # Count liquid financial assets explicitly. BEM 400 excludes several
        # non-liquid resources that are not yet modeled separately here.
        assets = spm_unit("spm_unit_cash_assets", period.this_year)

        return assets <= p.resources.limit

    def formula_2017_01_01(spm_unit, period, parameters):
        resources = parameters(period).gov.states.mi.mdhhs.fip.resources
        cash_eligible = mi_fip_resources_eligible.formula(spm_unit, period, parameters)

        # Value non-homestead real property at fair market value (BEM 400, p. 35).
        real_property_value = spm_unit.household(
            "household_other_real_estate_value", period.this_year
        )
        real_property_limit = resources.real_property_limit
        real_property_eligible = where(
            resources.real_property_limit_inclusive,
            real_property_value <= real_property_limit,
            real_property_value < real_property_limit,
        )
        return cash_eligible & real_property_eligible
