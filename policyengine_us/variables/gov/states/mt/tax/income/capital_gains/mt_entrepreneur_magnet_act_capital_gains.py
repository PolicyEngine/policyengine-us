from policyengine_us.model_api import *


class mt_entrepreneur_magnet_act_capital_gains(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana Entrepreneur Magnet Act qualifying net long-term capital gains"
    documentation = (
        "Net long-term capital gain from the sale or exchange of capital stock "
        "of a corporation that meets the conditions of MCA 15-30-3703, included "
        "in federal net capital gains. Montana taxes this gain at 0% "
        "(2026 Form 2, page 2, line 4)."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0370/section_0030/0150-0300-0370-0030.html",
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0370/section_0040/0150-0300-0370-0040.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2026_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=17",
    )
