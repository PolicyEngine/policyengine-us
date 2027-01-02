from policyengine_us.model_api import *


class hi_tanf_full_months_received(Variable):
    value_type = int
    entity = SPMUnit
    label = "Hawaii TANF full months received since the work notice"
    definition_period = MONTH
    quantity_type = STOCK
    default_value = -1
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7"
    defined_for = StateCode.HI
    documentation = (
        "Full, unprorated months received before this month, counted from the "
        "month after the work requirements notice. Enter each month separately: "
        "0 in the first full month, 1 in the second and 2 or more thereafter. "
        "Missing history (-1) counts as past both months except in the month "
        "after a 0 and for a new applicant qualifying only through pregnancy."
    )

    def formula(spm_unit, period, parameters):
        # Prevent a prior monthly entry from carrying forward.
        return -1
