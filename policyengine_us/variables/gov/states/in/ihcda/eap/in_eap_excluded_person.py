from policyengine_us.model_api import *


class in_eap_excluded_person(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Left out of another person's Indiana EAP household"
    defined_for = StateCode.IN
    reference = (
        # Section 3.3 (pages 20-21).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2025-2024.07.31.pdf#page=20",
        # Section 3.3 (pages 24-25).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=24",
        # Section 3.3 (pages 22-23).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=22",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].ihcda.eap.eligibility
        adult = person("age", period) >= p.adult_age
        # Section 3.3 leaves out foster children, and adults who live in a facility and
        # are "out of the household for three (3) months or longer". The month of the
        # application is not an input, so only a full year settles it. Homes with a stay
        # or a placement for part of the year are in in_eap_separate_household.
        months = period.get_subperiods(MONTH)
        all_year = np.all(
            [person("in_eap_excluded_in_month", month) for month in months], axis=0
        ) | (adult & person("in_out_of_home_care_facility", period))
        # It also leaves out foreign exchange students.
        exchange_student = person("in_eap_possible_exchange_student", period)
        return (all_year | exchange_student) & p.exclusions_apply
