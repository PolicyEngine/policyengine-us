from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    under_student_age_limit,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
    PARENT_AGE_GAP,
)


class ms_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross earned income after the student disregard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=469",
        # PDF pages 469-470
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=469",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.income.deductions
        share = person("ms_tanf_income_share", period)
        year = period.this_year
        member = person("ms_tanf_is_assistance_unit_member", period)
        child = member & person("ms_tanf_meets_child_age_limit", period)
        parent = (person("own_children_in_household", year) > 0) | (
            linked_child_count(person, year, child) > 0
        )
        age = person("age", year)
        dependent = person("is_tax_unit_dependent", year)
        unit = person.spm_unit
        # A dependent minor's caretaker can head the case without
        # being her parent, including when on SSI (pp. 193, 262).
        head = person("is_household_head", year)
        caretaker = (
            head
            & person("is_adult", year)
            & (member | person("ms_tanf_receives_ssi", period))
        )
        spouse = person("ssi_co_resident_spouse_index", year)
        minor_dependent = (age < p.student_disregard_age_limit) & (
            ~unit.any(head) | (dependent & (spouse < 0) & unit.any(caretaker))
        )
        # In the birthday year, keep counting the possible second
        # parent's wages when a younger child's parent link is missing.
        missing_id = (person("parent_1_id", year) == 0) | (
            person("parent_2_id", year) == 0
        )
        young_child = child & (age <= p.student_disregard_age_limit - PARENT_AGE_GAP)
        parent |= (
            (age == p.student_disregard_age_limit)
            & ~dependent
            & unit.any(young_child & missing_id)
        )
        # Half-time enrollment qualifies even for a full-time employee.
        dependent_student = (
            under_student_age_limit(person, period, p.student_disregard_age_limit)
            & member
            & (~parent | minor_dependent)
            & person("ms_tanf_attends_school_at_least_half_time", period)
            & ~person("ms_tanf_is_payee", period)
        )
        gross_earned = person("tanf_gross_earned_income", period)
        return where(dependent_student, 0, gross_earned * share)
