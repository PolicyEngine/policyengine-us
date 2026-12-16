from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_child_of_filer import (
    linked_filer_relationships,
)


def lives_with_filer(person, period):
    """The filer's home was the person's principal abode for over half the year."""
    # A tax unit can span households. Use membership even when the
    # situation supplies no numeric household IDs.
    home = person.household.reference_entity.members_entity_id
    head_home = person.tax_unit.max(where(person("is_tax_unit_head", period), home, -1))
    return (home == head_home) & person(
        "eitc_child_lived_with_taxpayer_more_than_half_year", period
    )


class head_of_household_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for head of household filing status"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2#b",
        "https://www.law.cornell.edu/uscode/text/26/7703#b",
        "https://www.law.cornell.edu/uscode/text/26/152#f_1",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # A spouse in this tax unit indicates a joint return. A separated
        # filer with a separate return has no spouse in the unit.
        married = tax_unit("tax_unit_married", period)
        # A decree already makes the taxpayer unmarried under 2(b)(2)(A).
        # A dependent's separation cannot put the filer under 7703(b).
        needs_living_apart_test = tax_unit.any(
            person("is_tax_unit_head_or_spouse", period)
            & person("is_separated", period)
            & ~person("is_separated_under_decree", period)
        )
        qualifying_child = person("is_irs_qualifying_child", period)
        related_dependent = person("is_qualifying_relative_dependent", period) & person(
            "is_related_to_head_or_spouse", period
        )
        # IRC 2(b)(1)(B) permits a separate home for a dependent parent.
        resident = lives_with_filer(person, period)
        parent = person("is_parent_of_filer_or_spouse", period)
        if np.any(related_dependent & ~resident & ~parent):
            _, linked_parent = linked_filer_relationships(person, period)
            parent = parent | linked_parent
        ordinary = tax_unit.any(
            qualifying_child | (related_dependent & (parent | resident))
        )

        # IRC 7703(b)(1) requires a resident 152(f)(1) child. A sibling
        # can meet 152(c) without being the filer's own child.
        resident_child = (
            resident & qualifying_child & person("is_irs_child_of_filer", period)
        )
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        separated = tax_unit.any(resident_child) & lived_apart
        surviving_spouse = tax_unit("surviving_spouse_eligible", period)
        return (
            ~married
            & ~surviving_spouse
            & where(needs_living_apart_test, separated, ordinary)
        )
