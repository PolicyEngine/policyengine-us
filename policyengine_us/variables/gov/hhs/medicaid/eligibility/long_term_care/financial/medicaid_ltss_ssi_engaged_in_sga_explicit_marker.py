from policyengine_us.model_api import *


class medicaid_ltss_ssi_engaged_in_sga_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for SSI substantial gainful activity override"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal marker set True for persons and years where "
        "ssi_engaged_in_sga was explicitly supplied so sparse overrides on one "
        "person never alter SGA evaluation for unrelated LTSS claimants."
    )

    def formula(person, period, parameters):
        return False
