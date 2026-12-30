from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ma_tafdc_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Massachusetts TAFDC assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "An unrelated child stays outside the unit unless the child is a "
        "parent. The model counts every adult in the home, such as a "
        "grandparent or an unrelated adult. 106 CMR 704.305(A)(1) does not list "
        "them. It lists the dependent child, the child's parent and the "
        "child's siblings who are themselves dependent children."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-305",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-330",
    )

    def formula(person, period, parameters):
        # The text of 106 CMR 704.305 read for this rule is in force since January 4, 2022.
        if period.start.year < 2022:
            return np.ones(person.count, dtype=bool)
        # Pregnancy eligibility does not extend the ordinary child age limits.
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility.age_limit
        student = person("is_in_secondary_school", period.this_year)
        child = person("age_in_month", period) < where(
            student, p.student_dependent, p.dependent
        )
        related = person("is_tafdc_related_to_head_or_spouse", period.this_year)
        year = period.this_year
        parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        return ~child | related | parent
