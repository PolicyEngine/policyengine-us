from policyengine_us.model_api import *


class medicaid_ltss_is_ssi_disabled_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for SSI disabled status override"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal marker set True for persons and years where is_ssi_disabled "
        "was explicitly supplied so sparse overrides on one person never alter "
        "disability evaluation for unrelated LTSS claimants."
    )

    def formula(person, period, parameters):
        return False
