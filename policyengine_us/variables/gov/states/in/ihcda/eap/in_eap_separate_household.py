from policyengine_us.model_api import *


class in_eap_separate_household(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "SPM unit is an Indiana EAP household of its own"
    defined_for = StateCode.IN
    reference = (
        # Section 3.3 (page 21).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2025-2024.07.31.pdf#page=21",
        # Sections 3.2-3.3 (pages 23-25).
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=23",
        # Sections 3.2-3.3 (pages 21-23).
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=21",
    )

    def formula(spm_unit, period, parameters):
        # Section 3.2 makes everyone in the residence one household. The PY2025 manual
        # counts roommates but not boarders. From PY2026 all SPM units of a home
        # stand alone in four kinds of homes, until an input settles them.
        p = parameters(period).gov.states["in"].ihcda.eap
        person = spm_unit.members
        age = person("age", period)
        adult = age >= p.eligibility.adult_age
        resident = person("in_eap_resident_type", period)
        unstated = resident == resident.possible_values.NOT_STATED
        if not p.eligibility.boarder_counted:
            # Keep the original treatment without entries. Otherwise two
            # units with unstated adults still leave the boarder question open.
            unknown = adult & unstated
            other_unknown = person.household.sum(unknown) > person.spm_unit.sum(unknown)
            return spm_unit.household.all(unstated) | spm_unit.household.any(
                unknown & other_unknown
            )
        # 1. Section 3.3 leaves out foster children and gives no age. A youth aged 18 or
        # over in foster care, alone or with an own child in an SPM unit in someone else's
        # home, can be a foster child or a roommate.
        foster = any_month(person, period, ["is_in_foster_care"])
        foster_youth = adult & unstated & foster & ~person.spm_unit.any(adult & ~foster)
        foster_home = spm_unit.household.any(foster_youth) & spm_unit.household.any(
            adult & ~foster
        )
        # 2. Section 3.2 counts a live-in caregiver of an elderly or disabled person, but
        # not the stipend for the care. An adult who has earnings and is in another SPM
        # unit than such a person can be a caregiver or a roommate, whose earnings count.
        # qualified_medicaid_waiver_payments marks the stipend of a caregiver, so it
        # settles who its recipient is.
        stipend_known = person("qualified_medicaid_waiver_payments", period) > 0
        counted = ~person("in_eap_excluded_person", period)
        unsettled = ~stipend_known & counted
        earner = (person("employment_income", period) > 0) | (
            person("self_employment_income", period) > 0
        )
        possible_caregiver = unsettled & adult & earner
        disabled = (
            person("is_disabled", period)
            | (person("social_security_disability", period) > 0)
            | any_month(person, period, ["ssi", "receives_ssi"])
        )
        elderly = age >= p.benefit.vulnerability.elderly_age
        may_need_care = unsettled & (elderly | disabled)
        in_other_units = person.household.sum(may_need_care) > person.spm_unit.sum(
            may_need_care
        )
        caregiver_home = spm_unit.household.any(possible_caregiver & in_other_units)
        # 3. Section 3.3 leaves out exchange students. An adult who can be one can also be
        # a roommate whose income counts. Such a home keeps the award that its other SPM
        # units get alone. Leaving the student out gives that award if there is one other
        # unit, everyone in it counts and nobody has a caregiver's stipend.
        possible_student = person("in_eap_possible_exchange_student", period)
        student = adult & unstated & possible_student & ~counted
        has_roommate = counted & (
            person.household.sum(counted) > person.spm_unit.sum(counted)
        )
        other_left_out = ~counted & ~possible_student
        student_home = spm_unit.household.any(student) & spm_unit.household.any(
            has_roommate | other_left_out | stipend_known
        )
        # 4. A foster child, or someone in a group home or another facility, for part of the
        # year counts or not depending on the month of the application.
        part_year = any_month(person, period, ["in_eap_excluded_in_month"]) & counted
        part_year_home = spm_unit.household.any(part_year)
        return foster_home | caregiver_home | student_home | part_year_home
