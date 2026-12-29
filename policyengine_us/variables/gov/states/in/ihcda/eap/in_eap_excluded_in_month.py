from policyengine_us.model_api import *


class in_eap_excluded_in_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "In a group home, foster child or adult in a facility this month for Indiana EAP"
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
        adult = person("age", period.this_year) >= p.adult_age
        # Section 3.3 leaves out persons of any age who live in a group home, foster
        # children, and adults in a correctional facility, a hospital or a nursing home.
        group_home = person("is_in_residential_care_facility", period)
        facilities = [
            "is_incarcerated",
            "is_in_medicaid_facility",
            "ssi_lives_in_medical_treatment_facility",
        ]
        in_facility = add(person, period, facilities) > 0
        resident = person("in_eap_resident_type", period.this_year)
        unstated = resident == resident.possible_values.NOT_STATED
        foster_child = unstated & person("is_in_foster_care", period)
        return group_home | where(adult, in_facility, foster_child)
