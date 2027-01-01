from policyengine_us.model_api import *


class ne_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "NE EITC amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2025/f_Individual_Income_Tax_Booklet.pdf#page=18",
        "https://revenue.nebraska.gov/files/doc/tax-forms/2021/f_1040n_booklet.pdf",
        "https://revenue.nebraska.gov/files/doc/2022_Ne_Individual_Income_Tax_Booklet_8-307-2022_final_5.pdf",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        federal_eitc = tax_unit("eitc", period)
        p = parameters(period).gov.states.ne.tax.income.credits
        credit = federal_eitc * p.eitc.fraction
        deduction = tax_unit("net_operating_loss_deduction", period)
        if not deduction.any():
            return credit
        earnings = tax_unit("eitc_earned_income", period)
        limit = round_(tax_unit("eitc_agi_limit", period))
        excluded = (deduction > 0) & (earnings + deduction >= limit)
        return where(excluded, 0, credit)
