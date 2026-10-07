from policyengine_us.model_api import *


class mt_itemized_deductions_indiv(Variable):
    value_type = float
    entity = Person
    label = "Montana itemized deductions when married couples are filing separately"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2022_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=7",
        "https://law.justia.com/codes/montana/2022/title-15/chapter-30/part-21/section-15-30-2131/",
        # MT Code § 15-30-2131 (2022) (1)
        # 2021 Form 2 instructions, line 9
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=27",
    )
    defined_for = "mt_married_filing_separately_on_same_return_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.deductions.itemized
        # Since we only compute the federal charitable deduction at the tax unit level,
        # we will split the value between each spouse
        charitable_deduction = (
            person.tax_unit("charitable_deduction", period) * p.spouse_allocation_rate
        )
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # Form 2 line 9 limits mortgage interest to the federally allowed amount.
        investment_interest = person("investment_interest_expense", period)
        mortgage_interest = person("deductible_mortgage_interest", period)
        interest_ded = investment_interest + mortgage_interest
        other_deductions = add(
            person,
            period,
            [
                "mt_misc_deductions",
                "mt_medical_expense_deduction_indiv",
                "mt_salt_deduction",
                "mt_federal_income_tax_deduction_indiv",
            ],
        )
        return head_or_spouse * (interest_ded + charitable_deduction + other_deductions)
