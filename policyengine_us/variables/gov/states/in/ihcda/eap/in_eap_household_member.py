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
        # housemates must be counted as household members" even when unrelated. The
        # PY2025 manual also left out boarders. The variables that add up members handle
        # that with boarder_counted. Guests of under three months, whom Section 3.3
        # leaves out, have no input. January status stands in for status at application.
        p = parameters(period).gov.states["in"].ihcda.eap.eligibility
        month = period.first_month
        adult = person("age", period) >= p.adult_age
        # Section 3.3 leaves out foster children. A youth aged 18 or over in foster care
        # counts: an SPM unit already holds the foster children under 22 whom its family
        # cares for, so a youth in another SPM unit is a roommate, and the manual does not
        # say whether one in the same SPM unit is still a foster child.
        foster_child = ~adult & person("is_in_foster_care", month)
        # Section 3.3 leaves out foreign exchange students. No input names them. An SPM
        # unit made up only of secondary school students who are neither citizens nor
        # qualified noncitizens can be one. Such a student in a larger SPM unit can be a
        # relative and counts.
        student = person("is_in_secondary_school", period) & ~person(
            "is_citizen_or_legal_immigrant", period
        )
        exchange_student = ~person.spm_unit.any(~student)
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
        left_out = foster_child | exchange_student | (adult & in_facility)
        # They are left out of someone else's household. Without another adult in the
        # home, or through PY2025 in the SPM unit, they are the household.
        home = person.household if p.boarder_counted else person.spm_unit
        return ~(left_out & home.any(adult & ~left_out))
