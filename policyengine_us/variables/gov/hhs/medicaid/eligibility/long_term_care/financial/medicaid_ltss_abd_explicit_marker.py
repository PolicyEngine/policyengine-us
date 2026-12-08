from policyengine_us.model_api import *


class medicaid_ltss_abd_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit input marker for is_ssi_aged_blind_disabled"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal per-person marker set True for a year when "
        "is_ssi_aged_blind_disabled is explicitly supplied for that person "
        "and year (preserving row provenance across mixed-year inputs, axis "
        "expansions, and dump/restore)."
    )
