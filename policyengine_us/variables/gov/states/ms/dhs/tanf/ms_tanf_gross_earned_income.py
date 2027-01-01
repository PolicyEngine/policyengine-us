from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    under_student_age_limit,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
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
        # With no identified head, retain the existing payee test for
        # children who remain minors all year (including a minor parent
        # in a grandparent's case). Do not extend it to the birthday year.
        minor_without_head = (
            person("age", year) < p.student_disregard_age_limit
        ) & ~person.spm_unit.any(person("is_household_head", year))
        # Half-time enrollment qualifies even for a full-time employee.
        dependent_student = (
            under_student_age_limit(person, period, p.student_disregard_age_limit)
            & member
            & (~parent | minor_without_head)
            & person("ms_tanf_attends_school_at_least_half_time", period)
            & ~person("ms_tanf_is_payee", period)
        )
        gross_earned = person("tanf_gross_earned_income", period)
        return where(dependent_student, 0, gross_earned * share)
