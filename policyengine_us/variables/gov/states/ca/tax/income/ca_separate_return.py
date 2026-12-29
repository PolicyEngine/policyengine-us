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
        "Otherwise the larger deduction applies. A separate filer gets the earned "
        "income, young child and foster youth credits only with a child and only "
        "after living apart from the partner. Enter "
        "eitc_spouses_lived_apart_last_six_months or "
        "eitc_legal_separation_and_apart_at_year_end. A parent who leaves the first "
        "one blank keeps the credits, so enter false if the partners lived together."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17073.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-ca-instructions.html",
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.html",
    )
