from policyengine_us.model_api import *


class mo_medicaid_ltss_pre_2024_unwinding_enrolled(Variable):
    value_type = bool
    entity = Person
    label = (
        "Missouri child remained enrolled in pre-2024 month awaiting unwinding renewal"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "Optional monthly flag indicating that a Missouri institutional child "
        "remained continuously enrolled in MO HealthNet during a pre-2024 "
        "month while awaiting Missouri's required PHE unwinding renewal "
        "(MO DSS IM-26; CMS SHO 25-001 p. 8), even if financial inputs in that "
        "pre-2024 month exceeded ordinary thresholds. When True, pre-2024 "
        "transition replay preserves enrollment into January 1, 2024 for the "
        "remainder of the child's current 12-month eligibility period; when "
        "False (default), a financially ineligible pre-2024 month represents "
        "an actual pre-2024 disenrollment that clears continuous eligibility."
    )
    reference = (
        "https://dssmanuals.mo.gov/2023/03/24/im-26-4/",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=8",
    )

    def formula(person, period, parameters):
        return False
