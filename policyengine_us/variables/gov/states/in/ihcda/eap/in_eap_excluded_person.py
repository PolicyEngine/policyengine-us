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
        p = parameters(period).gov.states["in"].ihcda.eap
        adult = person("age", period) >= p.eligibility.adult_age
        # Section 3.3 leaves out foster children and foreign exchange students. No input
        # names an exchange student: a secondary school student who is neither a citizen
        # nor a qualified noncitizen can be one, or can be a relative or a roommate. Such
        # students are left out only when no one else is in their SPM unit.
        foster = person("is_in_foster_care", period.first_month)
        exchange_student = person("is_in_secondary_school", period) & ~person(
            "is_citizen_or_legal_immigrant", period
        )
        exchange_unit = person.spm_unit.all(exchange_student)
        # Section 3.3 also leaves out adults who live in a correctional facility, a
        # hospital, a nursing home or a group home and are "out of the household for three
        # (3) months or longer". The first months of the year stand in for the three
        # months before the application.
        facilities = [
            "is_incarcerated",
            "is_in_medicaid_facility",
            "is_in_residential_care_facility",
            "ssi_lives_in_medical_treatment_facility",
        ]
        months = period.get_subperiods(MONTH)[: int(p.income.calculation_months)]
        away = np.all([add(person, month, facilities) > 0 for month in months], axis=0)
        in_facility = away | person("in_out_of_home_care_facility", period)
        return (foster & ~adult) | exchange_unit | (adult & in_facility)
