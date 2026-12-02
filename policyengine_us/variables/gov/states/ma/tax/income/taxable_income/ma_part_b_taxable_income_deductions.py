from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_before_floor_given_contribution_base,
)


class ma_part_b_taxable_income_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part B taxable income deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section3",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section1",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        tax = parameters(period).gov.states.ma.tax.income
        # (B)(a)(3): Taxes for retirement programs.
        # NB: The law only mentions FICA and FRRA, but mass.gov includes SECA.
        # https://www.mass.gov/service-details/learn-about-business-and-professional-income
        person = tax_unit.members
        SS_MEDICARE_VARIABLES = [
            "employee_social_security_tax",
            "employee_medicare_tax",
            "self_employment_social_security_tax",
            "self_employment_medicare_tax",
        ]
        fica_person = add(person, period, SS_MEDICARE_VARIABLES)
        fica_head = min_(
            tax.deductions.public_retirement_contributions,
            fica_person * person("is_tax_unit_head", period),
        )
        fica_spouse = min_(
            tax.deductions.public_retirement_contributions,
            fica_person * person("is_tax_unit_spouse", period),
        )
        fica = tax_unit.sum(fica_head) + tax_unit.sum(fica_spouse)
        # Bank interest deduction.
        filing_status = tax_unit("ma_filing_status", period)
        if tax.exemptions.interest.in_effect:
            bank_interest = add(tax_unit, period, ["taxable_interest_income"])
            bank_interest_deduction = min_(
                tax.exemptions.interest.amount[filing_status],
                bank_interest,
            )
        else:
            bank_interest_deduction = 0
        # (B)(a)(9): Rent deduction.
        rent = add(tax_unit, period, ["rent"])
        rent_deduction = tax.deductions.rent.share * rent
        rent_deduction = min_(
            rent_deduction,
            tax.deductions.rent.cap[filing_status],
        )
        # (B)(a)(13): Charitable contributions under the January 1, 2024 Code.
        charitable_deduction = (
            charitable_deduction_before_floor_given_contribution_base(
                tax_unit,
                period,
                parameters,
                tax_unit("positive_agi", period),
                cash_50_variable="charitable_cash_donations_50_pct_after_state_credits",
            )
        )
        # (B)(a)(14): Claim of right deduction.
        claim_of_right_deduction = tax_unit("ma_claim_of_right_deduction", period)
        # (B)(a)(19): 529 plan contribution deduction.
        plan_529_deduction = tax_unit("ma_529_deduction", period)
        return (
            fica
            + bank_interest_deduction
            + rent_deduction
            + charitable_deduction
            + claim_of_right_deduction
            + plan_529_deduction
        )
