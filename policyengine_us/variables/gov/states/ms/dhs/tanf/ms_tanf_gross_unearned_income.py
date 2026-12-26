from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class ms_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross unearned income"
    documentation = (
        "Child support entered on a parent or another caretaker who is left out "
        "of the case for SSI or immigration status belongs to the children. That "
        "includes a parent under 18 of a child in the case. The support counts in "
        "full when all of the family's children under 18 are in the case. When "
        "one of them is left out, too, the model splits the support equally among "
        "them, and only the part of the children in the case counts. A parent "
        "under 18 isn't one of these children for their own support. For the "
        "exact split, enter each child's support on that child."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=458",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=482",
    )

    def formula(person, period, parameters):
        share = person("ms_tanf_income_share", period)
        in_unit = person("ms_tanf_is_assistance_unit_member", period)
        child = person("ms_tanf_meets_child_age_limit", period)
        left_out = person("ms_tanf_receives_ssi", period) | ~person(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        child_in_unit = in_unit & child
        minor_parent = child & is_parent_of_any(person, period.this_year, child_in_unit)
        family_member = person("ms_tanf_is_family_member", period)
        paid_for_child = (
            family_member
            & ~in_unit
            & (~child | minor_parent)
            & left_out
            & person.spm_unit.any(child_in_unit)
        )
        # An amount entered on the caretaker doesn't show which child it is for,
        # so each of the family's children gets an equal part. A minor parent's
        # own support is for the other children.
        family_child = child & (family_member | in_unit)
        children = person.spm_unit.sum(family_child) - minor_parent
        part_in_unit = person.spm_unit.sum(child_in_unit) / max_(children, 1)
        support = person("child_support_received", period)
        return person("tanf_gross_unearned_income", period) * share + where(
            paid_for_child, support * (part_in_unit - share), 0
        )
