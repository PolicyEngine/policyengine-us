from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
    possible_parent,
)


class ma_tafdc_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Massachusetts TAFDC assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "An unrelated child stays outside the unit unless the child is a "
        "parent or pregnant. The model counts every adult in the home, such as a "
        "grandparent or an unrelated adult. 106 CMR 704.305(A)(1) does not list "
        "them. It lists the dependent child, the child's parent and the "
        "child's siblings who are themselves dependent children."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-305",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-330",
    )

    def formula(person, period, parameters):
        # Pregnancy eligibility does not extend the ordinary child age limits.
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility.age_limit
        student = person("is_in_secondary_school", period.this_year)
        child = person("age_in_month", period) < where(
            student, p.student_dependent, p.dependent
        )
        related = person("is_tafdc_related_to_head_or_spouse", period.this_year)
        # Another family's is_parent input can leave this one false, so the
        # person's own children count too.
        parent = possible_parent(person, period.this_year) | (
            linked_child_count(person, period.this_year) > 0
        )
        # 106 CMR 704.305(A)(4): a pregnant applicant is the unit.
        pregnant = person("is_pregnant", period.this_year)
        return ~child | related | parent | pregnant
