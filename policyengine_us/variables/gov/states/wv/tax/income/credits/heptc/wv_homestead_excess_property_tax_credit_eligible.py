from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wv.tax.income.credits.sctc.wv_sctc_eligible import (
    _family_unit_size,
    _meets_sctc_income_limit,
    _uses_verified_property_tax_facts,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    _is_supplied,
)


def _qualifies_for_heptc(tax_unit, period, parameters, poverty_guideline):
    federal_agi = tax_unit("adjusted_gross_income", period)
    senior_credit = tax_unit("wv_sctc", period)
    property_tax = add(tax_unit, period, ["real_estate_taxes"])
    gross_household_income = tax_unit("wv_gross_household_income", period)
    p = parameters(period).gov.states.wv.tax.income.credits.heptc.rate
    income_eligible = federal_agi <= p.fpg * poverty_guideline
    income_offset = max_(p.household_income * gross_household_income, 0)
    return (
        income_eligible
        & (property_tax > 0)
        & (property_tax - senior_credit > income_offset)
    )


def _ordinary_sctc_is_zero(tax_unit, period, parameters, family_size):
    p = parameters(period).gov.states.wv.tax.income.credits.sctc
    age = tax_unit.members("age", period)
    permanently_disabled = tax_unit.members(
        "is_permanently_and_totally_disabled", period
    )
    # Omitted ages all read as the default of 40, which doesn't show that nobody
    # is old enough. An omitted disability reads as no disability.
    age_is_unknown = not _is_supplied(tax_unit.simulation, "age", period)
    could_qualify = age_is_unknown | tax_unit.any(
        (age >= p.minimum_age) | permanently_disabled
    )
    return ~could_qualify | ~_meets_sctc_income_limit(
        tax_unit, period, parameters, family_size
    )


class wv_homestead_excess_property_tax_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the West Virginia homestead excess property tax credit"
    reference = (
        "https://code.wvlegislature.gov/11-21-23/",
        # PDF pages 11, 21
        "https://tax.wv.gov/Documents/PIT/2025/it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf#page=11",
        "https://tax.wv.gov/Documents/TaxForms/2021/it140.pdf#page=13",
        "https://tax.wv.gov/Documents/PIT/2022/PersonalIncomeTaxFormsAndInstructions.2022.pdf#page=14",
    )
    definition_period = YEAR
    defined_for = StateCode.WV

    def formula(tax_unit, period, parameters):
        tax_unit_fpg = tax_unit("tax_unit_fpg", period)
        return _qualifies_for_heptc(tax_unit, period, parameters, tax_unit_fpg)

    def formula_2025_01_01(tax_unit, period, parameters):
        # W. Va. Code 11-21-23(h)(2) counts the family unit residing in the home.
        family_size = _family_unit_size(tax_unit, period)
        state_group = tax_unit.household("state_group_str", period)
        family_fpg = fpg(family_size, state_group, period, parameters)
        qualifies = _qualifies_for_heptc(tax_unit, period, parameters, family_fpg)

        coordination_known = tax_unit("wv_heptc_coordination_available", period)
        amt = tax_unit("alternative_minimum_tax", period)
        dv_claim = tax_unit("wv_sctc_disabled_veteran_credit_claim_status", period)
        verified_eligible = coordination_known & (
            dv_claim == dv_claim.possible_values.NOT_CLAIMED
        )
        uses_verified_facts = coordination_known | _uses_verified_property_tax_facts(
            tax_unit, period
        )
        sctc_known = tax_unit("wv_sctc_eligible", period) | _ordinary_sctc_is_zero(
            tax_unit, period, parameters, family_size
        )
        ordinary_eligible = ~uses_verified_facts & sctc_known
        return qualifies & (amt == 0) & (verified_eligible | ordinary_eligible)
