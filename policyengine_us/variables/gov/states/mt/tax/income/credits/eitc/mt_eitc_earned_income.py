from policyengine_us.model_api import *


class mt_eitc_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal earned income used for the Montana EITC reduction"
    documentation = """
    Defaults to federal EITC earned income. If a return uses a different
    amount, enter the total earnings used for the supplied federal credit,
    including any dividends reported in mt_eitc_section_501d_income.
    For a 2021 lookback election, enter the elected 2019 amount for 2021.
    This input affects only the Montana calculation.
    """
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0230/section_0180/0150-0300-0230-0180.html",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=16",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        return tax_unit("eitc_earned_income", period)
