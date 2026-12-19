from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._co_denver_property_tax_relief_scaled_amount import (
    co_denver_property_tax_relief_applicants,
    co_denver_property_tax_relief_has_elderly_or_disabled,
    co_denver_property_tax_relief_household_income,
)


class co_denver_property_tax_relief_homeowner_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for the homeowner Denver Property Tax Relief"
    defined_for = "in_denver"
    definition_period = YEAR
    reference = "https://library.municode.com/co/denver/codes/code_of_ordinances?nodeId=TITIIREMUCO_CH53TAMIRE_ARTXIREPRTAASELLCOPROWTE_S53-492DE"  # 53-495 (d)

    def formula(spm_unit, period, parameters):
        pays_property_taxes = add(spm_unit, period, ["real_estate_taxes"]) > 0
        has_elderly_or_disabled = spm_unit("has_co_denver_dhs_elderly_disabled", period)
        count_dependents = add(spm_unit, period, ["tax_unit_dependents"])
        has_dependents = count_dependents > 0
        homeowners_with_elderly_or_disabled_or_dependents = (
            has_elderly_or_disabled | has_dependents
        ) & pays_property_taxes

        income = spm_unit("co_denver_property_tax_relief_income", period)
        homeowner_income_limit = spm_unit(
            "co_denver_property_tax_relief_homeowner_income_limit", period
        )

        homeowner_income_eligible = income <= homeowner_income_limit

        return (
            homeowners_with_elderly_or_disabled_or_dependents
            & homeowner_income_eligible
        )

    def formula_2025(spm_unit, period, parameters):
        pays_property_taxes = add(spm_unit, period, ["real_estate_taxes"]) > 0
        person = spm_unit.members
        owner_payer = person("real_estate_taxes", period) > 0
        owner_applicant = co_denver_property_tax_relief_applicants(
            spm_unit, period, owner_payer
        )
        has_elderly_or_disabled = co_denver_property_tax_relief_has_elderly_or_disabled(
            spm_unit, period, owner_payer
        )
        has_minor_dependent = spm_unit.any(
            person("is_tax_unit_dependent", period)
            & (person("age", period) < 18)
            & person.tax_unit.any(owner_applicant)
        )
        homeowners_with_qualifying_status = (
            has_elderly_or_disabled | has_minor_dependent
        ) & pays_property_taxes

        income = co_denver_property_tax_relief_household_income(spm_unit, period)
        homeowner_income_limit = spm_unit(
            "co_denver_property_tax_relief_homeowner_income_limit", period
        )
        homeowner_income_eligible = income <= homeowner_income_limit

        return homeowners_with_qualifying_status & homeowner_income_eligible
