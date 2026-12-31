from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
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
    from policyengine_us.variables.household.demographic.person._parent_links import (
        group_member_indices,
    )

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
    if (grandparent & (remaining > 0)).any():
        unlinked_filer = filing & ~has_parent_ids(person, period)
        for member in group_member_indices(person.tax_unit):
            younger_filer = (
                (member >= 0)
                & unlinked_filer[member]
                & (unit[member] == unit)
                & (age - age[member] >= PARENT_AGE_GAP)
            )
            remaining = remaining - (grandparent & younger_filer)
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

    return child, parent, not_parent, presumed & candidate


def parent_or_spouse(person, period, parameters):
    _, parent, not_parent, _ = parent_roles(person, period, parameters)
    age = person("age", period)
    spouse = person("ssi_co_resident_spouse_index", period)
    # Two adults far apart in age can be a parent and a grown child instead.
    years_apart = np.abs(age - age[spouse])
    # A shared parent can be in either slot and need not live here.
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    siblings = (
        (first != 0) & ((first == first[spouse]) | (first == second[spouse]))
    ) | ((second != 0) & ((second == first[spouse]) | (second == second[spouse])))
    inferred = person.marital_unit("is_couple_inferred_from_ages", period)
    relatives = inferred & ((years_apart >= PARENT_AGE_GAP) | siblings)
    married_to_parent = (spouse >= 0) & parent[spouse] & ~not_parent & ~relatives
    return parent | married_to_parent


class ca_tanf_has_other_adult(Variable):
    value_type = bool
    entity = SPMUnit
    label = "CalWORKs unit counts an adult who isn't a child's parent or that parent's spouse"
    documentation = (
        "The model counts everyone in the family unit who isn't on SSI. The manual "
        "leaves out a grandparent, a grown child or a friend of the parent (MPP "
        "82-820.3), and the father of an unborn child without another child in the "
        "unit (MPP 82-832.1(c)). So the maximum aid payment of such a unit is too "
        "high already. Its grant doesn't get an increase during the year. Parent ids "
        "name the parents. Without ids, a unique unused own-child count in "
        "the unit takes precedence over filing status. Two unmarried parents need ids. If "
        "only their ages suggest a couple and the two are at least 15 years apart, one "
        "can be the other's parent. A shared parent id also rules out an inferred couple."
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
