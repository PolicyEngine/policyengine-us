from policyengine_us.model_api import *


class ma_adoption_fee_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "Massachusetts adoption fee exemption"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MA
    documentation = (
        "Eligible fees paid during the tax year to an agency licensed to "
        "place children for adoption, for the adoption process of a minor "
        "child (Form 1, line 2f). The adoption need not be completed that "
        "year. Do not include fees paid or reimbursed by an employer and "
        "excluded from gross income under IRC section 137. This covers "
        "licensed agency fees only, in the year paid; it is separate from "
        "unreimbursed_adoption_expenses, which holds all unreimbursed adoption "
        "costs in the year the adoption becomes final."
    )
    reference = (
        # M.G.L. c. 62, section 3(B)(b)(5).
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section3",
        "https://www.mass.gov/info-details/personal-income-tax-exemptions#adoption-exemption",
    )
