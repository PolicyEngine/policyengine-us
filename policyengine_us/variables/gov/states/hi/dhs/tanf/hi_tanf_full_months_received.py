from policyengine_us.model_api import *


class hi_tanf_full_months_received(Variable):
    value_type = int
    entity = SPMUnit
    label = "Hawaii TANF prior full months after work notice"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7",
    )
    defined_for = StateCode.HI
    documentation = "Prior full, unprorated assistance months starting the month after notice of work requirements."

    def formula(spm_unit, period, parameters):
        # Use established receipt when the household does not supply a history.
        months = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
        return where(
            spm_unit("is_tanf_enrolled", period),
            months.full_months_before_reduction or 0,
            0,
        )
