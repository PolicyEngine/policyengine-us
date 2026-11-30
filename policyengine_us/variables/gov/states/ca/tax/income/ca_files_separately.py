from policyengine_us.model_api import *


class ca_files_separately(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Files a separate California return with a known partner deduction method"
    defined_for = StateCode.CA
    definition_period = YEAR
    documentation = (
        "Set this for a separate California return when the spouse or "
        "registered domestic partner's California deduction method is known. "
        "Set ca_separate_filer_itemizes to true for itemized deductions and "
        "false for the standard deduction. A joint federal return is modeled "
        "as a joint California return."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=FAM&sectionNum=297.5",
        "https://www.ftb.ca.gov/forms/2025/2025-540-ca-instructions.html",
    )
