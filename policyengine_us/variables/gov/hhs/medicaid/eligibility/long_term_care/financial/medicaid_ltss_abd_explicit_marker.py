from policyengine_us.model_api import *


class medicaid_ltss_abd_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS explicit ABD status input marker"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal marker set automatically when is_ssi_aged_blind_disabled is "
        "explicitly supplied for a person in a given year so per-person "
        "monthly-age ABD evaluation never bleeds across unrelated rows in "
        "multi-person simulations."
    )

    def formula(person, period, parameters):
        return False
