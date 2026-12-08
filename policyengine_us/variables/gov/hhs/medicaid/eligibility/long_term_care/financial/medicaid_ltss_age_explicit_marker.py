from policyengine_us.model_api import *


class medicaid_ltss_age_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit annual input marker for age in LTSS screens"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal per-person marker set by LTSS input preprocessing when a "
        "person explicitly supplies age for a given year, so one applicant's "
        "explicit age input does not disable another applicant's birth_year "
        "calculation."
    )

    def formula(person, period, parameters):
        sim = getattr(person, "simulation", None)
        if sim is None:
            return False
        age_h = person.get_holder("age")
        if age_h is None:
            return False
        bn = getattr(sim, "branch_name", "default")
        return period in set(age_h.get_input_periods(branch_name=bn))
