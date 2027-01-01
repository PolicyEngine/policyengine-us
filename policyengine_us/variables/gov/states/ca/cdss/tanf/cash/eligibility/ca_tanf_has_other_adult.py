from policyengine_us.model_api import *
from policyengine_us.tools.general import any_month
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
)

# A modelling choice, not a rule of the manual: from this many years between two adults
# whom no entry calls a couple, one can be the other's parent.
PARENT_AGE_GAP = 15

# Another modelling choice: from this many years between a claimed adult and the
# youngest child without known parents, the adult's child count covers younger filers
# first, as a grandparent's would. A birth at that age is rare. Mothers aged 45 to 54
# had about 7,000 of the 4,248,000 births of 2008 (Statistical Abstract of the United
# States: 2012, table 80, from Births: Final Data for 2008).
# https://www2.census.gov/library/publications/2011/compendia/statab/131ed/tables/vitstat.pdf#page=4
GRANDPARENT_AGE_GAP = 45


def parent_roles(person, period, parameters):
    """The children, the parents, adults who aren't one, and possible parents."""
    return family_roles(person, period, parameters)[:4]


def family_roles(person, period, parameters):
    """The roles of parent_roles and the claimed grandparents."""
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age", period)
    in_school = person("is_in_secondary_school", period)
    child = age < where(in_school, p.student, p.non_student)
    adult = ~child

    # Parents whom a child's ids name in the same unit.
    spm_unit = person.spm_unit.reference_entity
    unit = spm_unit.members_entity_id
    parent = np.zeros(person.count, dtype=bool)
    parent_unknown = child & (
        (person("parent_1_id", period) == 0) | (person("parent_2_id", period) == 0)
    )
    for index in co_resident_parent_indices(person, period):
        parent[index[child & (index >= 0) & (unit[index] == unit)]] = True
        parent_unknown = parent_unknown & (index < 0)

    # By default the oldest eligible filer counts as the parent,
    # unless an entry marks them as someone else. An adult on SSI, whom the unit
    # leaves out, can be the parent too.
    caretaker = person("is_grandparent_raising_grandchild", period)
    not_parent = (
        person("is_parent_or_grandparent_of_filer_or_spouse", period) | caretaker
    )
    with_child = person.tax_unit.any(parent_unknown)
    nobody_with_child = ~person.spm_unit.any(adult & with_child)
    candidate = adult & ~not_parent & (with_child | nobody_with_child)
    # Counts cover the household, including grown children. Use a remaining
    # count only if the unlinked children are in this unit and just one
    # eligible adult has such a count. Otherwise retain the filer preference.
    remaining = person("own_children_in_household", period) - linked_child_count(
        person, period
    )
    filing = person("is_tax_unit_head_or_spouse", period)
    # A claimed grandparent's count can mean the filer or spouse instead of the child.
    # Skip a filer with parent ids. A link to this adult has already used up one
    # child in linked_child_count, and other ids name somebody else.
    youngest = person.spm_unit.min(where(parent_unknown, age, np.inf))
    grandparent = (
        adult
        & person("is_tax_unit_dependent", period)
        & ~filing
        & (age - youngest >= GRANDPARENT_AGE_GAP)
    )
    filers_parent = np.zeros(person.count, dtype=bool)
    if (grandparent & (remaining > 0)).any():
        # A filer with countable income can also be the child's grown sibling, whose
        # income doesn't count. The entries can't tell, so the count stays as it is.
        receives_ssi = any_month(person, period, ["ssi", "receives_ssi"])
        income = person("ca_tanf_own_countable_income", period)
        earner = filing & ~receives_ssi & (income > 0)
        grandparent &= ~person.tax_unit.any(earner)
        unlinked_filer = filing & ~has_parent_ids(person, period)
        for member in group_member_indices(person.tax_unit):
            younger_filer = (
                (member >= 0)
                & unlinked_filer[member]
                & (unit[member] == unit)
                & (age - age[member] >= PARENT_AGE_GAP)
            )
            remaining = remaining - (grandparent & younger_filer)
            filers_parent |= grandparent & younger_filer
    local = (person.household.min(where(parent_unknown, unit, np.inf)) == unit) & (
        person.household.max(where(parent_unknown, unit, -np.inf)) == unit
    )
    counted = candidate & local & (remaining > 0)
    # A grandparent raising the child in place of the parents can file
    # jointly. Filing with that caretaker alone doesn't establish parenthood.
    raising_child = adult & caretaker & filing & with_child
    if raising_child.any():
        for member in group_member_indices(person.tax_unit):
            cofiling = (
                filing & (member >= 0) & (unit[member] == unit) & raising_child[member]
            )
            candidate = candidate & (~cofiling | counted)
    candidate = where(person.spm_unit.sum(counted) == 1, counted, candidate)
    filer = candidate & filing
    candidate = where(person.spm_unit.any(filer), filer, candidate)
    oldest = person.get_rank(spm_unit, -age, candidate) == 0
    presumed = person.spm_unit.any(parent_unknown) & ~person.spm_unit.any(parent)
    parent = parent | (presumed & oldest)
    # Somebody whose own children are all filers is the child's grandparent here.
    grandparent = filers_parent & (remaining <= 0) & ~parent & ~caretaker
    grandparent &= person.spm_unit.any(parent)

    return child, parent, not_parent, presumed & candidate, grandparent


def nonparent_relatives(person, period, child):
    """Adults whom the entries show to raise children without the parents.

    Either the ids of every child name two parents and neither lives here, or an
    entry marks a grandparent who raises the children. That grandparent's spouse,
    entered or on the same return, is a relative too.
    """
    unit = person.spm_unit
    no_parent = unit.any(child) & ~unit.any(person("ca_tanf_parent_or_spouse", period))
    if not no_parent.any():
        return no_parent
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    ids = person("person_id", period)
    elsewhere = (first != 0) & (second != 0) & (first != second)
    for other in household_member_indices(person):
        elsewhere &= (other < 0) | ((ids[other] != first) & (ids[other] != second))
    named = ~unit.any(child & ~elsewhere)
    marked = ~child & person("is_grandparent_raising_grandchild", period)
    filing = person("is_tax_unit_head_or_spouse", period)
    couple = filing & person.tax_unit.any(marked & filing) & unit.any(marked)
    spouse = person("ssi_co_resident_spouse_index", period)
    inferred = person.marital_unit("is_couple_inferred_from_ages", period)
    couple |= ~inferred & (spouse >= 0) & marked[spouse]
    # A count that no id uses up can mean a child of the adult's own.
    unused = person("own_children_in_household", period) > linked_child_count(
        person, period
    )
    return no_parent & ~child & (named | ((marked | couple) & ~unused))


def share_parent(first, second, other):
    # A shared parent can be in either slot and need not live here.
    return ((first != 0) & ((first == first[other]) | (first == second[other]))) | (
        (second != 0) & ((second == first[other]) | (second == second[other]))
    )


def outside_family(person, period, child, parent):
    """Adults ruled out as both parents and spouses under MPP 82-820.3."""
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    complete = (first != 0) & (second != 0) & (first != second)
    unit = person.spm_unit.reference_entity.members_entity_id
    home = person.household.reference_entity.members_entity_id
    one, two = co_resident_parent_indices(person, period)
    at_home = np.zeros(person.count, dtype=bool)
    for index in (one, two):
        local = (index >= 0) & (unit[index] == unit)
        complete &= (index < 0) | (local & ~child[index])
        at_home |= local
    settled = person.spm_unit.any(child) & ~person.spm_unit.any(
        child & ~(complete & at_home)
    )
    if not settled.any():
        return settled

    # An unresolved slot can mean an absent parent or duplicate IDs at home.
    ids = person("person_id", period)
    row = np.arange(person.count)
    ambiguous = (ids != 0) & ((ids == first) | (ids == second))
    for index in (one, two):
        ambiguous |= (index >= 0) & ((one[index] == row) | (two[index] == row))
    for other in household_member_indices(person):
        ambiguous |= (other >= 0) & (other != row) & (ids != 0) & (ids == ids[other])
    settled &= ~person.spm_unit.any(ambiguous | (~child & (ids == 0)))

    head = person("is_household_head", period)
    unique_head = head & (person.household.sum(head) == 1)
    partner = person("is_unmarried_partner_of_household_head", period)
    unrelated = ~person("is_related_to_head_or_spouse", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    filer = person("is_tax_unit_head_or_spouse", period)
    spouse = person("ssi_co_resident_spouse_index", period)
    inferred = person.marital_unit("is_couple_inferred_from_ages", period)
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    couple = person.marital_unit.nb_persons() == 2
    outside = settled & ~child & ~parent
    # Rule out a marriage to each parent. An age gap or separate return
    # alone cannot establish this, and an explicit marriage takes priority.
    for other in group_member_indices(person.spm_unit):
        is_parent = (other >= 0) & parent[other]
        direct = (
            (one == other) | (two == other) | (one[other] == row) | (two[other] == row)
        )
        nonspouse = (
            direct
            | share_parent(first, second, other)
            | (partner & unique_head[other])
            | (unrelated & filer[other] & (tax_unit == tax_unit[other]))
        )
        paired = couple & (marital_unit == marital_unit[other])
        married = ((spouse == other) | paired) & ~inferred
        outside &= ~is_parent | ((home == home[other]) & nonspouse & ~married)
    return outside


def parent_or_spouse(person, period, parameters):
    child, parent, not_parent, _ = parent_roles(person, period, parameters)
    age = person("age", period)
    spouse = person("ssi_co_resident_spouse_index", period)
    # Two adults far apart in age can be a parent and a grown child instead.
    years_apart = np.abs(age - age[spouse])
    # A shared parent can be in either slot and need not live here.
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    siblings = share_parent(first, second, spouse)
    inferred = person.marital_unit("is_couple_inferred_from_ages", period)
    relatives = inferred & ((years_apart >= PARENT_AGE_GAP) | siblings)
    married_to_parent = (spouse >= 0) & parent[spouse] & ~not_parent & ~relatives
    return parent | (married_to_parent & ~outside_family(person, period, child, parent))


class ca_tanf_has_other_adult(Variable):
    value_type = bool
    entity = SPMUnit
    label = "CalWORKs unit counts an adult who isn't a child's parent or that parent's spouse"
    documentation = (
        "The unit excludes SSI/SSP recipients. MPP 82-820.3 excludes adults "
        "established to be neither a parent nor a parent's spouse. Each child "
        "needs two distinct parent IDs and a parent in the unit. Family links and "
        "explicit nonspouse entries can disprove a marriage inferred from ages. "
        "One link each is enough for a grown sibling, a grandparent, an aunt or an "
        "uncle: the unit excludes them and their income when every child names a "
        "parent in the SPM unit, the ids show the relation and the adult has no "
        "qualifying role. Take a parent, a child and a grown sibling in Los Angeles "
        "in 2026. Removing $6,900 of counted sibling wages raises the grant by "
        "$4,011 because the two-person maximum is $2,889 lower. With no income the "
        "grant falls by $2,889. With "
        "other incomplete or ambiguous evidence, keep the existing membership and "
        "parent estimates. If these count an extra adult, the grant keeps "
        "January's maximum all year, unless the only adult in the unit is a "
        "relative who raises the children. Without ids, a unique unused own-child "
        "count in the unit takes precedence over filing status."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=25",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        child, _, _, possible_parent = parent_roles(person, period, parameters)
        # Without a child, the unit is the pregnant person alone (MPP 82-836.1).
        belongs = where(
            person.spm_unit.any(child),
            person("ca_tanf_parent_or_spouse", period),
            person("is_pregnant", period),
        )
        is_member = person("ca_tanf_is_assistance_unit_member", period)
        return spm_unit.any(~child & (is_member | possible_parent) & ~belongs)
