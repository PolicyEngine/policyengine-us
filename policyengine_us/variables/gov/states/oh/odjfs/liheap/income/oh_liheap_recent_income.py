from policyengine_us.model_api import *


class oh_liheap_recent_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OH
    label = "Ohio HEAP countable household income in the last 30 days"
    documentation = (
        "Enter the household's income for the last 30 days in dollars after "
        "the same exclusions and deductions as annual Ohio HEAP income. "
        "Enter zero for no income. Leave blank to use the last 12 months, "
        "which is appropriate for steady income."
    )
    default_value = -1
    reference = "https://www.clevelandohio.gov/sites/clevelandohio/files/aging/Home%20repair%20Applications/2025-2026_HEAP_application_B_W.pdf#page=1"
