from policyengine_us.model_api import *


class medicaid_ltss_birth_year_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit annual input marker for birth_year in LTSS screens"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal per-person marker set by LTSS input preprocessing when a "
        "person explicitly supplies birth_year for a given year, isolating "
        "birth_year-based age computation per person and per calendar year."
    )

    def formula(person, period, parameters):
        return False
