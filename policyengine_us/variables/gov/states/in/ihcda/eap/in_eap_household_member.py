from policyengine_us.model_api import *


class in_eap_household_member(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Counted as a member of the Indiana EAP household"
    documentation = (
        "Everyone entered in the home counts, except the people whom "
        "in_eap_excluded_person leaves out. That rule starts in program year 2021, and "
        "one award per residence starts in October 2025, with program year 2026. Through "
        "program year 2025 each SPM unit has its own award, because no input tells a "
        "roommate, who counts, from a boarder, who doesn't. Do not enter a guest who has "
        "been in the home for under three months and will stay for under three months: "
        "Section 3.3 keeps such a guest off the application. Do not enter money that "
        "reimburses a live-in caregiver for the costs of the care as employment_income: "
        "that input holds wages and salaries, and Section 3.2 does not count the money. "
        "Either entry can change one award by up to $625 a year in program years 2026 "
        "and 2027. It can also make the SPM units of a home stand alone, as in "
        "in_eap_separate_household. Then the awards of the home together can change by "
        "more, for example by $1,625."
    )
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
        # housemates must be counted as household members" even when unrelated. Section
        # 3.3 leaves out guests of under three months, who are not entered.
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
