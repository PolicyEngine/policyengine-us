from policyengine_us.model_api import *


class hi_tanf_work_reduction_applies(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Hawaii TANF work reduction applies to the enrolled unit"
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.HI
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7"
    documentation = (
        "Set to false during the first two full months counted after notice "
        "of work requirements or when the family is exempt. Enrolled units "
        "default to the continuing work-required standard."
    )
