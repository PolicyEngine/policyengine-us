from policyengine_us.model_api import *


class oh_owf_verified_private_adult_care(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF verified privately paid adult care"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Verified amount the assistance group paid from private funds for care "
        "for incapacitated adults living in the home during the month. Enter it "
        "for the group that paid, even if the adult is outside that group. "
        "A month without an entry counts as $0. An amount entered for a year is "
        "split over its twelve months."
    )

    def formula(spm_unit, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
