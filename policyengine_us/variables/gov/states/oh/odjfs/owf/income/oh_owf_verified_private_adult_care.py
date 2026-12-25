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
        "Enter each month, or one amount for the year, which is split over twelve "
        "months. A month without an entry counts as $0, and so does a single entry "
        "covering several months. Enter a year and its months together. In one run, "
        "do not mix some families' yearly entries with others' monthly entries."
    )

    def formula(spm_unit, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
