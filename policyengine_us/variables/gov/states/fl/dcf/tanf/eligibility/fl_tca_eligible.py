from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    YOUNGEST_PARENT_AGE,
    can_be_parent,
    is_child_in_own_unit,
    people_in_unit,
    with_linked_families,
    young_family_is_split,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


def lives_with_no_relative(person, period, minor_child):
    """Minor children whom the entries show living with nobody who is a relative.

    is_related_to_head_or_spouse speaks of the head of the child's own return and
    the head's husband or wife. So it settles the home only if nobody else there
    can be the child's relative or parent. Another person at home who is 18 or
    older, old enough to be the child's parent, or shown as a parent by a child
    count keeps the child eligible.
    """
    year = period.this_year
    filer = person("is_tax_unit_head_or_spouse", year)
    # Without entered roles, the model takes a second adult on the return for the
    # spouse. Outside the head's marital unit, that can be an unmarried partner.
    head = person("is_tax_unit_head", year)
    couple = filer & (head | person.marital_unit.any(head))
    first, second = co_resident_parent_indices(person, period)
    has_own_children = person("own_children_in_household", year) > 0
    unrelated = (
        minor_child
        & ~filer
        & ~person("is_related_to_head_or_spouse", year)
        & (first < 0)
        & (second < 0)
        # A count of own children on the return contradicts the entry.
        & ~person.tax_unit.any(filer & has_own_children)
    )
    if not unrelated.any():
        return unrelated
    age = person("age", year)
    month_age = person("age_in_month", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    own = np.arange(person.count)
    beside_filer = np.zeros(person.count, dtype=bool)
    possible_relative = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        other = (member >= 0) & (member != own)
        on_return = other & couple[member] & (tax_unit[member] == tax_unit)
        grown = (month_age[member] >= 18) | (age[member] - age >= YOUNGEST_PARENT_AGE)
        beside_filer |= on_return
        possible_relative |= other & ~on_return & (grown | has_own_children[member])
    return unrelated & beside_filer & ~possible_relative


class fl_tca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Florida TCA eligible"
    documentation = """
    A child with is_related_to_head_or_spouse set to false does not qualify
    if nobody else at home could be a parent or relative caretaker. For Florida
    cash assistance, leave this value true for a first cousin, niece, nephew
    or stepsibling.
    """
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.0252.html",
        "https://www.myflfamilies.com/services/public-assistance/temporary-cash-assistance",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        # A minor child who lives with somebody (section 414.095(2)(a)4), or a
        # pregnancy far enough along (section 414.095(5)). Somebody must also be
        # left to pay for: the only child may receive SSI, but not everybody.
        # A child without an adult in the SPM unit lives with somebody if an adult
        # has another one in the household. So does a young parent whose child can have
        # another SPM unit. If everybody there receives SSI, nobody can get a grant.
        # Parent ids can link a family between SPM units (see family_units).
        spm_unit = with_linked_families(spm_unit, period, parameters)
        members = spm_unit.members
        in_unit = members("fl_tca_is_in_filing_unit", period)
        minor_child = members("fl_tca_minor_child", period)
        unrelated = lives_with_no_relative(members, period, minor_child)
        # Two minor children alone need a named or possible parent among them.
        unit = spm_unit.members_entity_id
        named = np.zeros(members.count, dtype=bool)
        for parent in co_resident_parent_indices(members, period):
            named |= minor_child & (parent >= 0) & (unit[parent] == unit)
        # Somebody within the age limits can still be the one with whom another
        # child lives: a parent whom a child count shows, or an adult caretaker
        # relative of 18 or more (section 414.0252(11)) beside a younger child.
        shown_parent = (members("own_children_in_household", period.this_year) > 0) & (
            members.spm_unit.sum(minor_child) > minor_child
        )
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        of_age = members("age_in_month", period) >= adult_age
        adult_relative = of_age & members.spm_unit.any(
            minor_child & ~of_age & ~unrelated
        )
        caretaker = (
            ~minor_child
            | named
            | can_be_parent(members, period, minor_child)
            | shown_parent
            | adult_relative
        )
        shares_unit = (people_in_unit(spm_unit, period) > 1) & spm_unit.any(caretaker)
        split = young_family_is_split(members, period, parameters)
        residence = young_family_is_split(members, period, parameters, residence=True)
        shares_home = shares_unit | spm_unit.any(residence)
        # Section 414.0252(8): a minor child isn't married. The model never pairs
        # anybody under 18 because of their age, so an entry shows such a marriage.
        married = (members.marital_unit.nb_persons() == 2) & ~split
        has_child = (
            shares_home & spm_unit.any(minor_child & ~married & ~unrelated)
        ) | spm_unit.any(is_child_in_own_unit(members, period, parameters) & ~unrelated)
        pregnant = spm_unit.any(members("fl_tca_pregnancy_eligible", period) & in_unit)
        demographic_eligible = (has_child & spm_unit.any(in_unit)) | pregnant

        # Use federal immigration eligibility (at least one citizen or qualified
        # immigrant among the people who are left)
        immigration_eligible = spm_unit.any(
            members("is_citizen_or_legal_immigrant", period.this_year) & in_unit
        )

        # Must pass both income tests
        gross_income_eligible = spm_unit("fl_tca_gross_income_eligible", period)
        net_income_eligible = spm_unit("fl_tca_net_income_eligible", period)

        # Must pass resource test
        resource_eligible = spm_unit("fl_tca_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
            & resource_eligible
        )
