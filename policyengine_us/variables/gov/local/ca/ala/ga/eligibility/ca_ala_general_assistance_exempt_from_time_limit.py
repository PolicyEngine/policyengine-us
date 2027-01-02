from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)


def own_answer(person, name, period):
    """Use each person's monthly answer, falling back to their yearly answer.

    When monthly and yearly inputs share an array, Core can carry a
    single month's answer through the rest of the year.
    """
    stored = person(name, period)
    values = entered_values(person, name, period)
    if values is None or all(value is None for value in values):
        return stored
    return np.array([value is not None and bool(value) for value in values])


class ca_ala_general_assistance_exempt_from_time_limit(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from the Alameda County General Assistance time limit"
    definition_period = MONTH
    defined_for = "in_ala"
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=17"

    def formula(person, period, parameters):
        p = parameters(period).gov.local.ca.ala.general_assistance.time_limit
        year = period.this_year
        age = person("age_in_month", period)
        # 9-2-4.41. Use Marin's disability indicators in the absence of a
        # clinician's assessment. Blindness alone need not prevent work.
        disability = (
            person("is_disabled", year)
            | person("is_blind", year)
            | person("is_incapable_of_self_care", year)
            | person("meets_ssi_disability_criteria", year)
            | (person("social_security_disability", year) > 0)
        )
        youth = person("was_in_foster_care", year) & (
            age < p.former_foster_youth_age_limit
        )
        return (
            (age >= p.exempt_age)
            | disability
            | youth
            | person("is_in_substance_use_treatment_program", period)
            | own_answer(person, "ca_ala_general_assistance_unable_to_work", period)
        )
