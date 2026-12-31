from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_parent_or_grandparent_of_filer_or_spouse import (
    parent_of_filer_or_spouse,
)
from policyengine_us.variables.household.demographic.tax_unit.surviving_spouse_eligible import (
    relationship_to_head,
)


class head_of_household_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Qualifies for head of household filing status"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2#b",
        "https://www.law.cornell.edu/cfr/text/26/1.2-2#b_4",
        "https://www.law.cornell.edu/uscode/text/26/7703#b",
    )

    def formula(tax_unit, period, parameters):
        # tax_unit_married is true iff a spouse is present in this tax unit.
        # JOINT filers have the spouse in the same unit (married=true);
        # MFS filers have the spouse in a separate unit (married=false).
        # We use this signal to distinguish the IRC 7703(b) treated-unmarried
        # path (MFS, married=false) from a stray is_separated=true on a
        # JOINT filer (married=true), without reading filing_status and
        # creating a circular dependency through filing_status -> hoh_eligible.
        married = tax_unit("tax_unit_married", period)
        person = tax_unit.members
        # IRC 7703(b) "considered unmarried" applies to the taxpayer (head or
        # spouse), not to dependents. A separated dependent must not trigger
        # the 7703(b) child-only qualifying-person path.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        is_separated = tax_unit.any(is_head_or_spouse & person("is_separated", period))
        is_qualifying_child = person("is_irs_qualifying_child", period)
        # IRC 2(b)(3)(B) rules out a dependent who qualifies only by living
        # with the filer (152(d)(2)(H)) or only through a multiple support
        # agreement (152(d)(3)).
        related_relative = (
            person("is_qualifying_relative_dependent", period)
            & person("is_related_to_head_or_spouse", period)
            & ~person("is_claimed_under_multiple_support_agreement", period)
        )
        lived_with_filer = person(
            "eitc_child_lived_with_taxpayer_more_than_half_year", period
        )
        # IRC 2(b)(1)(B) permits a separate home for a parent, including a
        # grandparent who legally adopted the filer (26 CFR 1.2-2(b)(4)).
        # Many filers don't enter that a dependent is their parent, so age
        # decides: a dependent at least as old as the filer can be the parent,
        # and a younger one can't.
        age = person("age", period)
        is_head = person("is_tax_unit_head", period)
        head_age = person.tax_unit.max(where(is_head, age, -1))
        can_be_parent = (age >= head_age) & ~person(
            "is_grandparent_of_filer_or_spouse", period
        )
        related_relative &= (
            lived_with_filer | parent_of_filer_or_spouse(person, period) | can_be_parent
        )
        # The disability rule makes a dependent of any age a child, so a
        # disabled parent whom nobody entered as one is among the children.
        can_be_disabled_parent = (
            is_qualifying_child
            & ~person("is_qualifying_child_dependent", period)
            & can_be_parent
        )
        is_qualifying_child = is_qualifying_child & lived_with_filer
        # Under IRC 2(b)(1)(A), a newly inferred head marked as a
        # dependent cannot qualify by counting themselves.
        inferred_head = person("inferred_tax_unit_head", period) & is_head_or_spouse
        has_qualifying_person = tax_unit.any(
            (is_qualifying_child | can_be_disabled_parent | related_relative)
            & ~inferred_head
        )
        # IRC 7703(b) treated-unmarried status supports HoH only through the
        # child-abode path, not the broader qualifying-relative route.
        # IRC 7703(b)(1) further requires the taxpayer to file a separate
        # return: a JOINT filer who is separated cannot claim HoH because
        # the joint return forecloses the "considered unmarried" path.
        # IRC 7703(b)(1) needs a child in the home for more than half the year,
        # and 7703(b)(3) needs the spouse out of the household for the last
        # six months.
        # Section 152(f)(1) includes adult sons and daughters. Use the
        # ordinary age test only as a fallback for unknown relationships.
        resident_child = is_qualifying_child & person(
            "is_qualifying_child_dependent", period
        )
        if is_separated.any():
            child, other_relative = relationship_to_head(person, period)
            child = child | person("is_child_of_tax_head", period)
            child = child & lived_with_filer
            resident_child = ~other_relative & (
                resident_child | (child & (is_qualifying_child | related_relative))
            )
        treated_unmarried_qualifies = tax_unit.any(resident_child)
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        surviving_spouse = tax_unit("surviving_spouse_eligible", period)
        unmarried_qualifies = has_qualifying_person & ~married & ~is_separated
        # ~married masks the JOINT-with-is_separated=true case: a JOINT
        # filer cannot use IRC 7703(b)(1) because they have not filed a
        # separate return. MFS filers (spouse in a different tax unit) have
        # married=false and continue to qualify via this branch.
        separated_qualifies = (
            treated_unmarried_qualifies & is_separated & ~married & lived_apart
        )
        maintained_home = tax_unit("paid_more_than_half_home_costs", period)
        return (
            (unmarried_qualifies | separated_qualifies)
            & maintained_home
            & ~surviving_spouse
        )
