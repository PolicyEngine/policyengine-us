from policyengine_us.model_api import *


class sd_ssp_care_dependent_family_size(Variable):
    value_type = int
    entity = Person
    label = "South Dakota SSP care dependent family size at home"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:06:07",
        "https://sdlegislature.gov/api/Statutes/28-6-16.html",
    )
    documentation = (
        "Family size for the home maintained for qualifying dependent relatives "
        "who do not receive SSI. Enter zero when there is no qualifying family. "
        "Report community spouse status in medicaid_ltss_has_community_spouse. "
        "For family sizes beyond the published table, supply any approved "
        "deduction in sd_ssp_care_income_deductions."
    )
