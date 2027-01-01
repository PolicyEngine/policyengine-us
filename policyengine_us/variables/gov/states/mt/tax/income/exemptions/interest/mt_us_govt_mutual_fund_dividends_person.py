from policyengine_us.model_api import *


class mt_us_govt_mutual_fund_dividends_person(Variable):
    value_type = float
    entity = Person
    label = "Montana U.S. government mutual fund dividends for each person"
    documentation = (
        "Portion of us_govt_interest_person attributable to mutual fund "
        "dividends from U.S. government obligations (reported as non-qualified "
        "ordinary dividends on federal Form 1040 Line 3b rather than taxable "
        "interest on Line 2b), excluded from reducing taxable interest under "
        "Montana's senior interest exemption (Form 2 Subtractions Schedule "
        "Lines 2-3, ARM 42.15.215)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25",
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=42%2E15%2E215",
    )
    defined_for = StateCode.MT
