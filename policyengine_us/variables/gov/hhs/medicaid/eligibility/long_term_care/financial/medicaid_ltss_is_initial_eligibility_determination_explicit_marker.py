from policyengine_us.model_api import *


class medicaid_ltss_is_initial_eligibility_determination_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = (
        "Internal marker for explicit monthly initial eligibility determination input"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker set during situation preprocessing or set_input when "
        "a caller explicitly supplies medicaid_ltss_is_initial_eligibility_determination "
        "for a person-month, distinguishing explicit initial-application months "
        "from the default value for Maryland 6-month application window tracking."
    )
    reference = "https://regs.maryland.gov/us/md/exec/comar/10.09.24.04-1"
