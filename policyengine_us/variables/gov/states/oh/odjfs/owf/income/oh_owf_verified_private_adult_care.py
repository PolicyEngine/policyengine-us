from policyengine_us.model_api import *


class oh_owf_verified_private_adult_care(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF verified privately paid adult care"
    unit = USD
    definition_period = MONTH
    set_input = None
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Verified amount the assistance group paid from private funds for care "
        "for incapacitated adults living in the home during the month. Enter it "
        "for the group that paid, even if the adult is outside that group."
    )
