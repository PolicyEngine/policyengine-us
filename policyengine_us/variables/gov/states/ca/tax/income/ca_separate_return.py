from policyengine_us.model_api import *


class CASeparateReturn(Enum):
    NOT_ENTERED = "No California filing status override"
    PARTNER_ITEMIZES = "Separate return, partner itemizes"
    PARTNER_TAKES_STANDARD = "Separate return, partner takes the standard deduction"
    PARTNER_METHOD_UNKNOWN = "Separate return, partner's deduction method unknown"


class ca_separate_return(Variable):
    value_type = Enum
    possible_values = CASeparateReturn
    default_value = CASeparateReturn.NOT_ENTERED
    entity = TaxUnit
    label = "Separate California return and partner's deduction method"
    defined_for = StateCode.CA
    definition_period = YEAR
    documentation = (
        "A joint federal return stays joint. For a separate California return, "
        "enter the spouse's or registered domestic partner's method if known. "
        "Otherwise the larger deduction applies. From 2021, a parent with a "
        "qualifying child resident more than half the year who files separately "
        "only in California keeps otherwise allowed earned income, young child "
        "and foster youth credits if eitc_spouses_lived_apart_last_six_months "
        "is blank. A blank alone does not qualify a federal separate filer. "
        "Report different homes throughout the last six months (defaults to "
        "is_separated), or use eitc_legal_separation_and_apart_at_year_end "
        "for a qualifying written separation agreement and different homes at "
        "year end, even if the six-month answer is false. A decree of divorce "
        "or separate maintenance can establish unmarried status."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17052",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17052.1",
        "https://uscode.house.gov/us/usc/t26/s32/#d-2",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17073.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-ca-instructions.html",
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.html",
    )
