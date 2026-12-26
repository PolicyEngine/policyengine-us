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
        # housemates must be counted as household members" even when unrelated. Guests of
        # under three months, whom Section 3.3 leaves out, have no input.
        p = parameters(period).gov.states["in"].ihcda.eap.eligibility
        adult = person("age", period) >= p.adult_age
        left_out = person("in_eap_excluded_person", period)
        # They are left out of someone else's household. Without another adult in the
        # home, or through PY2025 in the SPM unit, they are the household.
        host = adult & ~left_out
        separate = person.spm_unit("in_eap_separate_household", period)
        hosted = where(separate, person.spm_unit.any(host), person.household.any(host))
        # From PY2026 the inputs do not settle who belongs to a home whose SPM units
        # stand alone, so nobody is left out there.
        settled = ~separate | (not p.boarder_counted)
        return ~(left_out & hosted & settled)
