from policyengine_us.model_api import *


class in_eap_household_member(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Counted as a member of the Indiana EAP household"
    defined_for = StateCode.IN
    reference = (
        # Sections 3.2-3.3 (pages 19-21).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2025-2024.07.31.pdf#page=19",
        # Sections 3.2-3.3 (pages 23-25).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=23",
        # Sections 3.2-3.3 (pages 21-23).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=21",
    )

    def formula(person, period, parameters):
        # Section 3.2 lists everyone living in the residence, and "any roommates or
        # housemates must be counted as household members" even when unrelated. SPM units
        # that stand alone are in in_eap_separate_household. Guests of under three months,
        # whom Section 3.3 leaves out, have no input. January status stands in for status
        # at application.
        p = parameters(period).gov.states["in"].ihcda.eap.eligibility
        month = period.first_month
        adult = person("age", period) >= p.adult_age
        # Section 3.3 leaves out foster children and foreign exchange students. No input
        # names an exchange student: a secondary school student who is neither a citizen
        # nor a qualified noncitizen can be one, or can be a relative or a roommate. Such
        # students are left out only when no one else is in their SPM unit.
        foster = person("is_in_foster_care", month)
        exchange_student = person("is_in_secondary_school", period) & ~person(
            "is_citizen_or_legal_immigrant", period
        )
        exchange_unit = person.spm_unit.all(exchange_student)
        # Section 3.3 also leaves out adults who live in a correctional facility, a
        # hospital, a nursing home or a group home.
        facilities = [
            "is_incarcerated",
            "is_in_medicaid_facility",
            "is_in_residential_care_facility",
            "ssi_lives_in_medical_treatment_facility",
        ]
        in_facility = (add(person, month, facilities) > 0) | person(
            "in_out_of_home_care_facility", period
        )
        left_out = (foster & ~adult) | exchange_unit | (adult & in_facility)
        # They are left out of someone else's household. Without another adult in the
        # home, or in an SPM unit that stands alone, they are the household.
        host = adult & ~left_out
        separate = person.spm_unit("in_eap_separate_household", period)
        hosted = where(
            separate,
            person.spm_unit.any(host),
            person.household.any(host & ~separate),
        )
        return ~(left_out & hosted)
