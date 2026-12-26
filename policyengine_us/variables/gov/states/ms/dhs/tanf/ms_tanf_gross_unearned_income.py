from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    is_under_age_limit,
)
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
        "Enter child support in child_support_received on the child it is for, if "
        "you know it. It counts for a child in the case, and it doesn't count for "
        "a child under 18 on SSI. An amount entered on a parent or another "
        "caretaker doesn't show which child it is for, so the model assumes an "
        "equal part for each of the family's children. That is an assumption, not "
        "law. If one child is on SSI and the support is only for the other one, "
        "the grant is too high until the support is entered on that child. "
        "When the caretaker is left out of the case for SSI or immigration status, "
        "only the parts of the children in the case count. That includes a parent "
        "under 18 of a child in the case. When the caretaker is in the case, the "
        "part of each child on SSI doesn't count, unless the ids of these children "
        "name only other people in the home. Support entered on a relative of 21 "
        "or older who isn't in the family, such as a grandmother next to the "
        "child's parent, counts for the children in the case, too, unless the "
        "relative's own ids name a parent in the home. "
        "The family's children are the children under 18. A person of 18 to 20 on "
        "SSI is one of them, too, if their parent_1_id or parent_2_id names the "
        "caretaker. For the relative outside the family, so is anyone of 18 to 20 "
        "whose ids name the relative. From 21 on, the duty of support has normally "
        "ended. A parent under 18 isn't one of them for their own support, and a "
        "person of 18 or older who is left out isn't one of them if their own child "
        "is in the case. The same goes for a parent under 18 on SSI. "
        "Support entered on a parent under 18 who is in the case counts in full, as "
        "their own. If it is for their child on SSI, enter it on that child. "
        "Support entered on a parent of 18 to 20 in the case whose child is on SSI "
        "counts as that child's. If it is the parent's own, enter it in "
        "financial_assistance instead. "
        "Support entered on a parent under 18 who is left out counts as the "
        "support of that parent's child. If the parent is on SSI, leave out "
        "support that is paid for them."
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
        # The payee can also be a relative outside the family, such as a
        # grandmother next to the child's parent (PDF page 482). An amount entered
        # on a person under 21, or on somebody's child in the home, is their own.
        first, second = co_resident_parent_indices(person, year)
        names_no_parent = (first < 0) & (second < 0)
        p = parameters(period).gov.states.ms.dhs.tanf
        can_be_supported = is_under_age_limit(person, period, p.child_support_age_limit)
        relative = (
            person("is_related_to_head_or_spouse", year)
            & ~family_member
            & ~in_unit
            & ~can_be_supported
            & names_no_parent
        )
        # An amount entered on the caretaker doesn't show which child it is for,
        # so each of the family's children gets an equal part.
        family_child = child & (family_member | in_unit)
        # A caretaker in the case can be paid for a child on SSI, whose income
        # doesn't count. The child's ids can show that the caretaker is another
        # person in the home.
        ssi_left_out = on_ssi & ~in_unit
        ssi_child = family_child & ssi_left_out
        unnamed_ssi_child = ssi_child & names_no_parent
        # From 18 until the duty of support ends, a person is a child only of a
        # caretaker whom their ids name.
        older_child = ~child & can_be_supported & (in_unit | ~has_child_in_unit)
        older_ssi_children = linked_child_count(
            person, year, older_child & ssi_left_out
        )
        # Support entered on a parent under 18 in the case counts as their own.
        paid_for_ssi_child = (
            in_unit
            & ~child
            & (
                is_parent_of_any(person, year, ssi_child)
                | person.spm_unit.any(unnamed_ssi_child)
                | (older_ssi_children > 0)
            )
        )
        # The caretaker of a minor parent is the payee for that parent's child,
        # too (PDF page 152). If the minor parent is on SSI, the support is for
        # the child. A minor parent's own support is for the other children.
        counted_child = family_child & ~(ssi_left_out & minor_parent)
        own_support = counted_child & minor_parent
        counted_children = person.spm_unit.sum(counted_child)
        children = max_(counted_children + older_ssi_children - own_support, 1)
        ssi_children = (
            person.spm_unit.sum(ssi_child & counted_child) + older_ssi_children
        )
        children_in_unit = person.spm_unit.sum(child_in_unit)
        relatives_children = max_(
            counted_children + linked_child_count(person, year, older_child), 1
        )
        relatives_children_in_unit = children_in_unit + linked_child_count(
            person, year, older_child & in_unit
        )
        part = select(
            [paid_for_child, paid_for_ssi_child, relative],
            [
                children_in_unit / children,
                1 - ssi_children / children,
                relatives_children_in_unit / relatives_children,
            ],
            default=share,
        )
        support = person("child_support_received", period)
        return person("tanf_gross_unearned_income", period) * share + support * (
            part - share
        )
