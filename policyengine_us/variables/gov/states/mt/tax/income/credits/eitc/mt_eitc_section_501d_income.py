from policyengine_us.model_api import *


class mt_eitc_section_501d_income(Variable):
    value_type = float
    entity = Person
    label = "Section 501(d) income included in federal EITC earned income"
    documentation = """
    Enter only section 501(d) agricultural organization dividends included
    in the earned income used to calculate the federal EITC. The IRS excludes
    dividends from earned income and a member's pro rata share of section
    501(d) income from net self-employment earnings. Leave this input at zero
    for dividends excluded from federal earned income.

    If the model's earned income differs from the amount used to calculate
    the federal EITC, supply that amount as the tax unit's eitc_earned_income.
    A supplied eitc must come from the same federal calculation. For a 2021
    federal lookback election, enter the 2019 earnings used for the credit
    as eitc_earned_income for 2021.
    """
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0230/section_0180/0150-0300-0230-0180.html",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=9",
        "https://www.irs.gov/pub/irs-pdf/p5627.pdf#page=7",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=16",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=14",
    )
    defined_for = StateCode.MT
