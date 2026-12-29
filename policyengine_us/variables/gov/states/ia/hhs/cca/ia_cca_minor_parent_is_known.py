from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._application_family import (
    family_of,
)
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    child_count,
    has_in_home_provider,
    has_unlinked_child,
    hours_are_open,
    is_child_of,
    is_in_care,
    is_in_paid_care,
    is_minor,
    may_have_unnamed_parent,
    parent_rows,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class ia_cca_minor_parent_is_known(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Parent ids show if a minor parent applies for Iowa CCA"
    documentation = """
    From January 2023, enter parent_1_id and parent_2_id for both parents
    at home, including the father. Name the teen on each of the teen's
    children, even outside paid care. Enter unrelated filers in separate
    tax units. A child count alone cannot identify a parent.
    This is true if a child is in paid care and parent ids show whether that
    child's parent is a minor in the SPM unit. The minors in question have a
    child in the household or are out of school. This is false if one of them
    may be the parent of a child in paid care who has no ids, or if the
    children in care belong to two or more minors who don't share them. A minor
    with a linked child may be that parent too, unless own_children_in_household
    shows whose the other children are. It is also false if someone reports a
    child whom no id links, and that person may be the other parent of a minor's
    child in care or that child may belong to the minor's family. And it is false
    if the sources disagree on the hours of work that the minor needs. If the
    adults apply too, it is false unless the entries also show one family on
    their application. Last, it is false if the only bill for in-home care is
    entered for a minor's child and may cover the others.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/01-11-2023.441.170.pdf#page=4",
        "https://www.legis.iowa.gov/docs/code/599.1.pdf",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=2",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=5",
        "https://www.legis.iowa.gov/docs/code/237A.13.pdf",
    ]

    def formula_2023_01_01(spm_unit, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.ia.hhs.cca
        person = spm_unit.members
        minor = is_minor(person, period, parameters)
        in_care = is_in_paid_care(person, period)
        has_linked_child = minor & (child_count(person, year) > 0)
        reports_child = has_unlinked_child(person, period)
        is_out_of_school = (
            minor
            & (person("age", year) >= p.eligibility.child_age_limit)
            & ~person("is_full_time_student", year)
        )
        may_have_unlinked_child = (minor & reports_child) | (
            is_out_of_school & ~has_linked_child
        )
        has_no_ids = in_care & ~has_parent_ids(person, year)
        # Another child in care who has no ids may also be the child of a minor
        # with a linked child, such as a twin. A count settles this: the minor's
        # own, or an adult's that covers every minor without a named parent.
        reported = person("own_children_in_household", year)
        has_no_count = has_linked_child & (reported == 0)
        others_without_count = person.spm_unit.sum(has_no_count) > has_no_count
        unlinked = (reported - child_count(person, year)) * person("is_adult", year)
        has_no_parent = ~person("is_adult", year) & (parent_rows(person, year)[0] < 0)
        is_counted = spm_unit.max(unlinked) >= spm_unit.sum(has_no_parent)
        is_unclear = (
            spm_unit.any(may_have_unlinked_child) & spm_unit.any(has_no_ids)
        ) | (spm_unit.any(has_no_ids & others_without_count) & ~is_counted)
        minors_child_in_care = in_care & is_child_of(person, year, minor)
        is_open = (
            minors_child_in_care
            & (
                is_child_of(person, year, reports_child)
                | may_have_unnamed_parent(person, period, reports_child)
            )
        ) | (in_care & may_have_unnamed_parent(person, period, minor & reports_child))
        # The adults may apply for the other children.
        others_child_in_care = in_care & ~minors_child_in_care
        _, _, is_settled = family_of(person, period, parameters, others_child_in_care)
        is_adults_family_open = spm_unit.any(others_child_in_care) & ~spm_unit.any(
            is_settled
        )
        # One bill for in-home care may cover children of both families.
        in_home = is_in_care(person, period) & has_in_home_provider(person, period)
        minors_in_home = in_home & is_child_of(person, year, minor)
        others_in_home = in_home & ~minors_in_home
        is_bill_open = (
            spm_unit.any(minors_in_home & in_care)
            & spm_unit.any(others_in_home)
            & ~spm_unit.any(others_in_home & in_care)
            & (spm_unit.sum(minors_in_home) < p.payment.in_home_min_children)
        )
        minors_children = spm_unit.sum(minors_child_in_care)
        own_children_in_care = child_count(person, year, minors_child_in_care)
        shares_all_children = spm_unit.any(
            minor & (own_children_in_care == spm_unit.project(minors_children))
        )
        return (
            spm_unit.any(has_linked_child | may_have_unlinked_child)
            & spm_unit.any(in_care)
            & ~is_unclear
            & ~spm_unit.any(is_open)
            & ~is_adults_family_open
            & ~is_bill_open
            & ~hours_are_open(spm_unit, period, parameters, minors_child_in_care)
            & ((minors_children == 0) | shares_all_children)
        )
