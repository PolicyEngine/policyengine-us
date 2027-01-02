from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.tax.income.deductions.itemized.general._limitation import (
    limited_deductions,
)


class mt_non_medical_itemized_deductions_indiv(Variable):
    value_type = float
    entity = Person
    label = "Montana itemized deductions other than medical expenses when married couples are filing separately"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=33",
        # 2021 Form 2 line 9 includes qualified mortgage insurance premiums
        # allowed on the federal return, after the federal AGI phase-out.
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2022_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=7",
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0310/0150-0300-0210-0310.html",
        # MCA § 15-30-2131(1) (2021)
        "https://mca.legmt.gov/bills/2019/mca/title_0150/chapter_0300/part_0210/section_0010/0150-0300-0210-0010.html",
        # MCA 15-30-2101: "Internal Revenue Code" means the IRC as amended
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=38",
        # 2023 Form 2 instructions, itemized deductions line 9: home mortgage
        # interest "allowed by federal law", limited to the first $750,000 of
        # acquisition debt incurred after Dec. 15, 2017
    )
    defined_for = "mt_married_filing_separately_on_same_return_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.deductions.itemized
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        share = p.spouse_allocation_rate
        # Worksheet VI-IDL limits each column separately. Attribute the
        # federal deduction by gifts, keeping the joint split if unknown.
        if period.start.year >= 2017 and p.limitation.rate:
            gifts = head_or_spouse * add(
                person,
                period,
                [
                    "resolved_charitable_cash_donations_50_pct",
                    "resolved_charitable_cash_donations_non_50_pct",
                    "resolved_charitable_non_cash_donations_50_pct",
                    "resolved_charitable_non_cash_donations_non_50_pct",
                    "resolved_charitable_capital_gain_donations_50_pct",
                    "resolved_charitable_capital_gain_donations_non_50_pct",
                ],
            )
            total_gifts = person.tax_unit.sum(gifts)
            share = np.divide(
                gifts,
                total_gifts,
                out=np.full_like(gifts, share),
                where=total_gifts > 0,
            )
        charitable_deduction = person.tax_unit("charitable_deduction", period) * share
        # The interest deduction is the sum of mortagage and investment interest expenses
        investment_interest = person("investment_interest_expense", period)
        # Montana allows the mortgage interest federal law allows, so interest
        # on acquisition debt above the IRC 163(h)(3) caps is not deductible
        # (MCA 15-30-2131(1)(a); Form 2 instructions, itemized line 9).
        mortgage_interest = person("deductible_mortgage_interest", period)
        # Apply the federal phase-out first, then allocate the allowed
        # premiums according to each spouse's payments on both residences.
        mortgage_insurance = person(
            "deductible_mortgage_insurance_premiums_indiv", period
        )
        interest_ded = investment_interest + mortgage_interest + mortgage_insurance
        other_deductions = add(
            person,
            period,
            [
                "mt_misc_deductions",
                "mt_casualty_loss_deduction_indiv",
                "mt_misc_deductions_subject_to_floor_indiv",
                "mt_child_dependent_care_expense_deduction",
                "mt_salt_deduction_indiv",
                "mt_federal_income_tax_deduction_indiv",
            ],
        )
        # Both the medical allocation candidates and the final separate
        # columns use this subtotal. Worksheet VI-IDL excludes medical costs.
        total = interest_ded + charitable_deduction + other_deductions
        return head_or_spouse * limited_deductions(
            person, period, parameters, total, separate=True
        )
