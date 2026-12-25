from policyengine_us.model_api import *
from policyengine_us.tools.mt_filing_choice import mt_separate_filing_is_cheaper


class mt_files_separately(Variable):
    value_type = bool
    entity = TaxUnit
    label = "married couple files separately on Montana tax return"
    documentation = (
        "Through 2023, married taxpayers could file separately on one Montana return. "
        "The election compares tax before refundable credits (line 20 on the "
        "2021–2023 Forms 2). "
        "PolicyEngine chooses separate filing when the two columns' combined "
        "liability is lower than the joint liability by more than one cent "
        "plus a float32 roundoff allowance. The allowance equals float32 "
        "precision times the larger absolute liability. PolicyEngine keeps "
        "joint filing within that tolerance."
    )
    reference = (
        # Former MCA 15-30-2602(2): taxpayers may elect a joint return.
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0260/section_0020/0150-0300-0260-0020.html",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=11",
        # 2022 Form 2 line 20 is tax after nonrefundable credits.
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2022_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=1",
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income
        if not p.married_filing_separately_on_same_return_allowed:
            return False
        separate = add(
            tax_unit, period, ["mt_income_tax_before_refundable_credits_indiv"]
        )
        joint = tax_unit("mt_income_tax_before_refundable_credits_joint", period)
        return mt_separate_filing_is_cheaper(separate, joint)
