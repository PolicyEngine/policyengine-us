from policyengine_us.model_api import *


class mo_ccs_continuing_provider(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.MO
    default_value = False
    label = "Child's provider has participated continuously in Missouri Child Care Subsidy since September 2025"
    documentation = (
        "True if the child's provider was paid under the program in September "
        "2025 and has taken part since. Where the rates of October 2025 are "
        "lower, such a provider keeps the September 2025 rate. The 2025 rate "
        "workbook covers October 1, 2025 to June 30, 2026. The state's page "
        "gives no end date for the protection, so the model sets none."
    )
    reference = "https://dese.mo.gov/childhood/child-care-subsidy/child-care-subsidy-rates-and-sliding-fees"
