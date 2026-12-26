from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_any,
    linked_child_count,
)


class ms_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross unearned income"
    documentation = (
        "Child support entered on a parent or another caretaker who is left out "
        "of the case for SSI or immigration status belongs to the children. That "
        "includes a parent under 18 of a child in the case. The support counts in "
        "full when all of the family's children are in the case. When one of them "
        "is left out, too, the model splits the support equally among them, and "
        "only the part of the children in the case counts. When the caretaker is "
        "in the case, the model takes out the equal part of each child on SSI, "
        "unless the ids of these children name only other people in the home. "
        "The family's children are the children under 18. A person of 18 or older "
        "on SSI is one of them, too, if their parent_1_id or parent_2_id names the "
        "caretaker. A parent under 18 isn't one of them for their own support, and "
        "a person on SSI isn't one of them if their own child is in the case. "
        "For the exact split, enter each child's support on that child. "
        "That doesn't work for a parent under 18 who is left out or whose child "
        "is on SSI: support entered there counts as the support of that parent's "
        "child. If the parent is on SSI, leave out support that is paid for them."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=152",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=458",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=482",
    )

    def formula(person, period, parameters):
        year = period.this_year
        share = person("ms_tanf_income_share", period)
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        child = person("ms_tanf_meets_child_age_limit", period)
        on_ssi = person("ms_tanf_receives_ssi", period)
        left_out = on_ssi | ~person("is_citizen_or_legal_immigrant", year)
        child_in_unit = in_unit & child
        has_child_in_unit = is_parent_of_any(person, year, child_in_unit)
        minor_parent = child & has_child_in_unit
        family_member = person("ms_tanf_is_family_member", period)
        paid_for_child = (
            family_member
            & ~in_unit
            & (~child | minor_parent)
            & left_out
            & person.spm_unit.any(child_in_unit)
        )
        # An amount entered on the caretaker doesn't show which child it is for,
        # so each of the family's children gets an equal part.
        family_child = child & (family_member | in_unit)
        # A caretaker in the case can be paid for a child on SSI, whose income
        # doesn't count. The child's ids can show that the caretaker is another
        # person in the home.
        ssi_left_out = on_ssi & ~in_unit
        ssi_child = family_child & ssi_left_out
        first, second = co_resident_parent_indices(person, year)
        unnamed_ssi_child = ssi_child & (first < 0) & (second < 0)
        # From 18 on, a person on SSI is a child only of a caretaker whom their
        # ids name.
        older_ssi_children = linked_child_count(
            person, year, ssi_left_out & ~child & ~has_child_in_unit
        )
        paid_for_ssi_child = in_unit & (
            is_parent_of_any(person, year, ssi_child)
            | (~child & person.spm_unit.any(unnamed_ssi_child))
            | (older_ssi_children > 0)
        )
        # The caretaker of a minor parent is the payee for that parent's child,
        # too (PDF page 152). If the minor parent is on SSI, the support is for
        # the child. A minor parent's own support is for the other children.
        counted_child = family_child & ~(ssi_left_out & minor_parent)
        own_support = counted_child & (minor_parent | paid_for_ssi_child)
        children = max_(
            person.spm_unit.sum(counted_child) + older_ssi_children - own_support, 1
        )
        ssi_children = (
            person.spm_unit.sum(ssi_child & counted_child) + older_ssi_children
        )
        part = select(
            [paid_for_child, paid_for_ssi_child],
            [
                person.spm_unit.sum(child_in_unit) / children,
                1 - ssi_children / children,
            ],
            default=share,
        )
        support = person("child_support_received", period)
        return person("tanf_gross_unearned_income", period) * share + support * (
            part - share
        )
