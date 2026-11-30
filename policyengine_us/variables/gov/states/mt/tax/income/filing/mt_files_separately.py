from policyengine_us.model_api import *
from policyengine_us.tools.mt_filing_choice import mt_separate_filing_is_cheaper


class mt_files_separately(Variable):
    value_type = bool
    entity = TaxUnit
    label = "married couple files separately on Montana tax return"
    documentation = (
        "Married taxpayers may choose joint or separate filing on Montana Form 2. "
        "PolicyEngine chooses separate filing when its combined tax falls "
        "below the joint tax by more than one cent plus a float32 roundoff "
        "allowance. The allowance equals float32 precision times the larger "
        "of the separate columns' summed absolute taxes and the absolute "
        "joint tax. PolicyEngine keeps joint filing within that tolerance. "
        "When the 2021 rebate applies, the election compares Form 2 line 20 "
        "before refundable credits, the same liability used to cap the rebate."
    )
    reference = (
        # Former MCA 15-30-2602(2): taxpayers may elect a joint return.
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0260/section_0020/0150-0300-0260-0020.html",
        # MCA 15-30-2191(1), (2) and (6): the rebate uses the reported line 20.
        "https://mca.legmt.gov/bills/2024/mca/title_0150/chapter_0300/part_0210/section_0910/0150-0300-0210-0910.html",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=11",
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income
        if not p.married_filing_separately_on_same_return_allowed:
            return False
        if p.credits.rebate.amount["SEPARATE"] > 0:
            columns = tax_unit.members(
                "mt_income_tax_before_refundable_credits_indiv", period
            )
            joint = tax_unit("mt_income_tax_before_refundable_credits_joint", period)
            return mt_separate_filing_is_cheaper(tax_unit.sum(columns), joint)
        columns = tax_unit.members("mt_income_tax_indiv", period)
        joint = tax_unit("mt_income_tax_joint", period)
        magnitude = tax_unit.sum(np.abs(columns))
        return mt_separate_filing_is_cheaper(tax_unit.sum(columns), joint, magnitude)
