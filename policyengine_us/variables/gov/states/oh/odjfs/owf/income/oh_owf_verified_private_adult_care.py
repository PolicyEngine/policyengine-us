from policyengine_us.model_api import *


class oh_owf_verified_private_adult_care(Variable):
    value_type = float
    entity = Person
    label = "Ohio OWF verified privately paid adult care"
    unit = USD
    definition_period = MONTH
    set_input = None
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Verified amount the assistance group paid from private funds for care "
        "for this adult living in the home during the month."
    )
