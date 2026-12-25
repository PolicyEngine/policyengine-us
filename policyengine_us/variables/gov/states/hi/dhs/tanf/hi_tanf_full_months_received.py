from policyengine_us.model_api import *


class hi_tanf_full_months_received(Variable):
    value_type = int
    entity = SPMUnit
    label = "Hawaii TANF full months received since the work notice"
    definition_period = MONTH
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7"
    defined_for = StateCode.HI
    documentation = (
        "Full, unprorated months the family ever received, counted from the "
        "month after its notice of work requirements. By default an enrolled "
        "family has used its months at the full standard and others have none."
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
        enrolled = spm_unit("is_tanf_enrolled", period)
        return enrolled * p.full_months_before_reduction
