from policyengine_us.model_api import *


class mt_income_tax_before_refundable_credits_unit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana income tax before refundable credits"
    unit = USD
    definition_period = YEAR
    reference = (
        # Former MCA 15-30-2602(2): election to file jointly.
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0260/section_0020/0150-0300-0260-0020.html",
        # Former MCA 15-30-2131(1)(a): itemized deductions.
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0310/0150-0300-0210-0310.html",
        # 2021 Montana Form 2, lines 15-20: deductions through tax after
        # nonrefundable credits.
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2021_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        files_separately = tax_unit("mt_files_separately", period)
        indiv = add(tax_unit, period, ["mt_income_tax_before_refundable_credits_indiv"])
        joint = tax_unit("mt_income_tax_before_refundable_credits_joint", period)
        return where(files_separately, indiv, joint)
