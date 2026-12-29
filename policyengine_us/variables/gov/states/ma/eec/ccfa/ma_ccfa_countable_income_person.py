from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_is_parent import (
    OwnEntries,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    possible_parent,
)

# A modeling choice, not a rule: someone less than this many years younger is not
# taken for a person's child.
PARENT_AGE_GAP = 15


def count_may_mean_others(person, year, child):
    """Whether a person's own child count may mean nobody in ``child``.

    The count then isn't larger than the number of other people whom it may mean:
    the person's dependents, or the filers who claim the person, without parent
    ids and young enough. If one of these people, or such an adult with another
    tax return, reports a child, a grandparent may live here. Such adults are then
    in the number too, and an is_parent entry without a count may mean only them.
    """
    count = person("own_children_in_household", year)
    linked = linked_child_count(person, year)
    reported_parent = person("is_parent", year) | (count > 0) | (linked > 0)
    other = ~child & ~has_parent_ids(person, year)
    age = person("age", year)
    dependent = person("is_tax_unit_dependent", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    dependents = person.filled_array(0)
    other_filers = person.filled_array(0)
    young_parent = person.filled_array(False)
    for member in household_member_indices(person):
        young_enough = (member >= 0) & (age - age[member] >= PARENT_AGE_GAP)
        candidate = young_enough & other[member]
        same_return = tax_unit[member] == tax_unit
        own_dependent = candidate & dependent[member] & same_return
        # A filer who claims the person may be the person's child too.
        own_dependent |= candidate & same_return & dependent & ~dependent[member]
        other_filer = candidate & ~dependent[member] & ~same_return
        dependents += own_dependent
        other_filers += other_filer
        young_parent |= (own_dependent | other_filer) & reported_parent[member]
    others = dependents + where(young_parent, other_filers, 0)
    unnamed = count - linked
    return where(unnamed > 0, unnamed <= others, young_parent)


def is_parent_of_child_in_care(person, period):
    """Whether each person is a parent of a child who gets the care.

    606 CMR 10.04(2)(a)3 counts the income of "the parents living with the child
    receiving financial assistance". A child with parent ids belongs to the
    residents they name. A child without ids belongs to a reported parent on the
    same tax return, also if an is_parent entry in another household masks the
    parent's child count. ma_ccfa_is_parent is broader: it also covers parents of
    other residents and nonparent tax unit heads.
    """
    year = period.this_year
    # Only a child with days in care receives assistance. If no eligible child in
    # the family has days entered, any of them may be in care.
    child = person("ma_ccfa_eligible_child", period)
    in_care = child & (person("childcare_attending_days_per_month", year) > 0)
    child = where(person.spm_unit.any(in_care), in_care, child)
    # Each person's own newest entry holds, as in ma_ccfa_is_parent.
    own = OwnEntries(person, year, period.start)
    child_without_ids = child & ~has_parent_ids(own, year)
    return (linked_child_count(own, year, child) > 0) | (
        possible_parent(own, year)
        & ~count_may_mean_others(own, year, child)
        & (person.tax_unit.sum(child_without_ids) > 0)
    )


class ma_ccfa_countable_income_person(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts CCFA countable income for a person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=37",
        "https://web.archive.org/web/20231018152139/https://www.mass.gov/doc/interim-income-eligible-child-care-financial-assistance-program-policies-october-1-2023/download#page=12",
        "https://www.mass.gov/doc/eec-policy-advisory-field-operations-2023-4-child-care-financial-assistance/download#page=3",
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=13",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.income.countable_income
        gross = add(person, period, p.sources.earned + p.sources.unearned)
        is_parent = person("ma_ccfa_is_parent_in_month", period)
        earned = add(person, period, p.sources.earned)
        if p.exclusions.minor_earnings_in_effect:
            minor = person("is_child", period.this_year)
            gross = gross - where(minor, earned, 0)

        lottery = person("ma_ccfa_lottery_income", period)
        parent_lottery = lottery
        if np.any(lottery > 0):
            childs_parent = is_parent_of_child_in_care(person, period)
            parent_lottery = where(childs_parent, lottery, 0)
        if p.only_parent_income_in_effect:
            return where(is_parent, gross + parent_lottery, 0)

        # Support paid is deducted from aggregated household income in
        # ma_ccfa_countable_income, without capping it at the payer's income.
        dependent = person("is_tax_unit_dependent", period.this_year)
        dependent_income = where(dependent, max_(gross - earned + lottery, 0), 0)
        # A dependent's own unearned income counts, also if they are a parent.
        parent_income = gross + where(dependent, lottery, parent_lottery)
        return where(is_parent, parent_income, dependent_income)
