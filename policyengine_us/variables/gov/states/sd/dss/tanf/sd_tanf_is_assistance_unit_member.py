from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_dependent_child import (
    FULL_TIME_SECONDARY_AGE_LIMIT,
)


def receives_ssi(person, period):
    return (person("ssi", period) > 0) | person("receives_ssi", period)


class sd_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Included in the South Dakota TANF payment standard"
    definition_period = MONTH
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html"
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        child = person("sd_tanf_dependent_child", period)
        parent = person("sd_tanf_parent_of_dependent_child", period)
        age = person("monthly_age", period)
        # Preserve the parent schedule benchmark for units without children,
        # including pregnant applicants.
        adults_only = ~person.spm_unit.any(age < FULL_TIME_SECONDARY_AGE_LIMIT)
        return (child | parent | adults_only) & ~receives_ssi(person, period)
