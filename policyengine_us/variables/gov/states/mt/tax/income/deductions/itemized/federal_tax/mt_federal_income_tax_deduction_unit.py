from policyengine_us.model_api import *


class mt_federal_income_tax_deduction_unit(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Montana federal income tax deduction for the entire tax unit"
    reference = (
        "https://law.justia.com/codes/montana/2021/title-15/chapter-30/part-21/section-15-30-2131/",
        # MT Code § 15-30-2131 (2021) (1)(b)
        # List of federal income taxes (PDF page 23)
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=23",
    )
    unit = USD
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.mt.tax.income.deductions.itemized.federal_income_tax
        # Federal income tax deduction eliminated in 2024 under SB 399
        if not p.applies:
            return 0
        filing_status = tax_unit("filing_status", period)
        federal_income_tax_limit = p.cap[filing_status]

        # The repayment of excess advance premium tax credit comes out: it is
        # not on Montana's list of federal income taxes.
        federal_income_tax = max_(
            tax_unit("income_tax_before_refundable_credits", period)
            - tax_unit("excess_advance_ptc_repayment", period),
            0,
        )
        # The federal income tax deduction is attributed to the head in any case
        # as we currently do not have a way to determine individual federal income tax before credits.
        return min_(federal_income_tax, federal_income_tax_limit)
