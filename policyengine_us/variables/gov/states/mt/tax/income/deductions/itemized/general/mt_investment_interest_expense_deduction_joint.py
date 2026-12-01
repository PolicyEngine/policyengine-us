from policyengine_us.model_api import *


class mt_investment_interest_expense_deduction_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana investment interest deduction for joint returns"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = [
        # Printed pp. 20–21 and 31
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=27",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=7",
    ]

    def formula(tax_unit, period, parameters):
        federal = tax_unit("investment_interest_expense_deduction", period)
        government_interest = max_(
            0, tax_unit_non_dep_add(tax_unit, period, ["us_govt_interest_person"])
        )
        federal_income = tax_unit("form_4952_net_investment_income", period)
        montana_income = max_(0, federal_income - government_interest)
        return where(government_interest > 0, min_(federal, montana_income), federal)

    def formula_2024(tax_unit, period, parameters):
        return tax_unit("investment_interest_expense_deduction", period)
