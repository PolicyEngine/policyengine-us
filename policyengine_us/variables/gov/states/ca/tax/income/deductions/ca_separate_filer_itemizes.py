from policyengine_us.model_api import *


class ca_separate_filer_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = (
        "Spouse or registered domestic partner itemizes on a separate California return"
    )
    defined_for = StateCode.CA
    definition_period = YEAR
    documentation = (
        "True identifies a separate California return and a partner who "
        "itemizes. When the partner takes the standard deduction, set "
        "ca_files_separately to true and this input to false. A joint federal "
        "return is modeled as a joint California return."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17073.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html",
    )
