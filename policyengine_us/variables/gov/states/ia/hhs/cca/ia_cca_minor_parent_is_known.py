from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    child_count,
    has_unlinked_child,
    is_child_of,
    is_in_paid_care,
    is_minor,
    may_have_unnamed_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class ia_cca_minor_parent_is_known(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Parent ids show if a minor parent applies for Iowa CCA"
    documentation = """
    This is true if a child is in paid care and parent ids show whether that
    child's parent is a minor in the SPM unit. The minors in question have a
    child in the household or are out of school. This is false if one of them
    may be the parent of a child in paid care who has no ids, or if the
    children in care belong to two or more minors who don't share them. It is
    also false if someone reports a child whom no id links, and that person may
    be the other parent of a minor's child in care or that child may belong to
    the minor's family.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=2",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
    ]

    def formula(spm_unit, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.ia.hhs.cca
        person = spm_unit.members
        minor = is_minor(person, period, parameters)
        in_care = is_in_paid_care(person, period)
        has_linked_child = minor & (child_count(person, year) > 0)
        reports_child = has_unlinked_child(person, period)
        # Before 2027, the earnings of a minor out of school counted.
        is_out_of_school = (
            minor
            & (person("age", year) >= p.eligibility.child_age_limit)
            & ~person("is_full_time_student", year)
        )
        may_have_unlinked_child = (minor & reports_child) | (
            is_out_of_school & ~has_linked_child
        )
        is_unclear = spm_unit.any(may_have_unlinked_child) & spm_unit.any(
            in_care & ~has_parent_ids(person, year)
        )
        minors_child_in_care = in_care & is_child_of(person, year, minor)
        is_open = (
            minors_child_in_care
            & (
                is_child_of(person, year, reports_child)
                | may_have_unnamed_parent(person, period, reports_child)
            )
        ) | (in_care & may_have_unnamed_parent(person, period, minor & reports_child))
        minors_children = spm_unit.sum(minors_child_in_care)
        own_children_in_care = child_count(person, year, minors_child_in_care)
        shares_all_children = spm_unit.any(
            minor & (own_children_in_care == spm_unit.project(minors_children))
        )
        return (
            p.income.count_minor_parent_earnings
            & spm_unit.any(has_linked_child | may_have_unlinked_child)
            & spm_unit.any(in_care)
            & ~is_unclear
            & ~spm_unit.any(is_open)
            & ((minors_children == 0) | shares_all_children)
        )
