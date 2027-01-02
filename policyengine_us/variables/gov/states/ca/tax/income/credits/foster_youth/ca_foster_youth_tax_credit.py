from policyengine_us.model_api import *


class ca_foster_youth_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "California foster youth tax credit"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The return must be allowed a positive CalEITC. Without earned income, "
        "the CalEITC is zero and neither filer can claim the foster youth credit."
    )
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17052.2.",
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.html",
        "https://www.ftb.ca.gov/forms/2026/2026-3514-booklet.html",  # Step 10
    )
    defined_for = "ca_eitc"

    adds = ["ca_foster_youth_tax_credit_person"]
