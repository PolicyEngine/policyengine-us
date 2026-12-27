from policyengine_us.model_api import *


class mo_ccs_continuing_provider(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.MO
    default_value = False
    label = "Child's provider has participated continuously in Missouri Child Care Subsidy since September 2025"
    reference = "https://dese.mo.gov/childhood/child-care-subsidy/child-care-subsidy-rates-and-sliding-fees"
