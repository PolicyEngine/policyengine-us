from policyengine_core.errors import ParameterNotFoundError
from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.wv.tax.income.credits.sctc.wv_sctc_eligible import (
    _family_unit_size,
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


class wv_homestead_excess_property_tax_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the West Virginia homestead excess property tax credit"
    reference = (
        "https://code.wvlegislature.gov/11-21-23/",
        # PDF pages 11, 21
        "https://tax.wv.gov/Documents/PIT/2025/it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf#page=11",
        "https://tax.wv.gov/Documents/PIT/2024/it140.PersonalIncomeTaxFormsAndInstructions.2024.pdf#page=11",
        "https://tax.wv.gov/Documents/TaxForms/2021/it140.pdf#page=13",
        "https://tax.wv.gov/Documents/PIT/2022/PersonalIncomeTaxFormsAndInstructions.2022.pdf#page=14",
    )
    definition_period = YEAR
    defined_for = StateCode.WV

    def formula(tax_unit, period, parameters):
        tax_unit_fpg = tax_unit("tax_unit_fpg", period)
        return _qualifies_for_heptc(tax_unit, period, parameters, tax_unit_fpg)

    def formula_2012_01_01(tax_unit, period, parameters):
        # W. Va. Code 11-21-23(h)(2) counts the family unit residing in the home.
        family_size = _family_unit_size(tax_unit, period)
        state_group = tax_unit.household("state_group_str", period)
        guideline = where(
            family_size == tax_unit("tax_unit_size", period),
            tax_unit("tax_unit_fpg", period),
            fpg(family_size, state_group, period, parameters),
        )
        qualifies = _qualifies_for_heptc(tax_unit, period, parameters, guideline)
        # The 2024 HEPTC worksheet bars a simultaneous disabled veteran claim.
        if period.start.year == 2024:
            dv_claim = tax_unit("wv_sctc_disabled_veteran_credit_claim_status", period)
            qualifies = qualifies & (dv_claim != dv_claim.possible_values.CLAIMED)
        # W. Va. Code 11-21-23(g): from 2012 no credit for a homestead owned
        # in part by a person who is not a low income person.
        co_owner_bar = tax_unit("wv_heptc_co_owner_over_income_limit", period)
        # W. Va. Code 11-21-23(e) bars filers subject to federal AMT.
        try:
            amt = tax_unit("alternative_minimum_tax", period)
        except ParameterNotFoundError:
            # Early returns can supply AGI but lack federal parameters needed
            # to compute AMT. Preserve eligibility unless AMT is established.
            return qualifies & ~co_owner_bar
        return qualifies & (amt == 0) & ~co_owner_bar

    def formula_2025_01_01(tax_unit, period, parameters):
        # W. Va. Code 11-21-23(h)(2) counts the family unit residing in the home.
        family_size = _family_unit_size(tax_unit, period)
        state_group = tax_unit.household("state_group_str", period)
        family_fpg = fpg(family_size, state_group, period, parameters)
        # Missing covered tax leaves the computed senior credit at zero. With
        # separate $10 refund minima, that can increase the amount applied by
        # just under $20 when both actual credits would fall below the minima.
        qualifies = _qualifies_for_heptc(tax_unit, period, parameters, family_fpg)
        amt = tax_unit("alternative_minimum_tax", period)
        dv_claim = tax_unit("wv_sctc_disabled_veteran_credit_claim_status", period)
        dv_claimed = dv_claim == dv_claim.possible_values.CLAIMED
        co_owner_bar = tax_unit("wv_heptc_co_owner_over_income_limit", period)
        return qualifies & (amt == 0) & ~dv_claimed & ~co_owner_bar
