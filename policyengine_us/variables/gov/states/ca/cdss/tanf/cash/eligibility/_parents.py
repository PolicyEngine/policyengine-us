from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)

# A modelling choice, not a rule of the manual: from this many years between two adults
# whom no entry calls a couple, one can be the other's parent.
PARENT_AGE_GAP = 15


def calworks_parents(spm_unit, period, parameters):
    """The adults of each CalWORKs family, its parents, and who else may be one.

    Returns three yes-or-no values for each person:

    - adult: not a child by the TANF age limits;
    - parent: a child's parent or that parent's spouse. Parent ids name the parents.
      Without ids, the only adult or married couple in the child's tax unit counts as
      the parents. In a family without a child it is the pregnant person;
    - may be a parent: an adult of the child's tax unit, if no id names a parent.
    """
    person = spm_unit.members
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age", period)
    in_school = person("is_in_secondary_school", period)
    child = age < where(in_school, p.student, p.non_student)
    adult = ~child

    # Parents whom a child's ids name in the same unit.
    unit = spm_unit.members_entity_id
    parent = np.zeros(person.count, dtype=bool)
    parent_unknown = child & (
        (person("parent_1_id", period) == 0) | (person("parent_2_id", period) == 0)
    )
    for index in co_resident_parent_indices(person, period):
        parent[index[child & (index >= 0) & (unit[index] == unit)]] = True
        parent_unknown = parent_unknown & (index < 0)

    # Otherwise the oldest adult in the child's tax unit counts as the parent,
    # unless an entry marks them as someone else. An adult on SSI, whom the unit
    # leaves out, can be the parent too.
    not_parent = person("is_parent_or_grandparent_of_filer_or_spouse", period) | person(
        "is_grandparent_raising_grandchild", period
    )
    with_child = person.tax_unit.any(parent_unknown)
    nobody_with_child = ~person.spm_unit.any(adult & with_child)
    candidate = adult & ~not_parent & (with_child | nobody_with_child)
    oldest = person.get_rank(spm_unit, -age, candidate) == 0
    presumed = person.spm_unit.any(parent_unknown) & ~person.spm_unit.any(parent)
    parent = parent | (presumed & oldest)

    spouse = person("ssi_co_resident_spouse_index", period)
    # Two adults far apart in age can be a parent and a grown child instead, and two
    # with the same parent are siblings. An id of 0 means unknown.
    years_apart = np.abs(age - age[spouse])
    parent_ids = [person(f"parent_{n}_id", period) for n in (1, 2)]
    siblings = np.any(
        [
            (own != 0) & (own == other[spouse])
            for own in parent_ids
            for other in parent_ids
        ],
        axis=0,
    )
    not_a_couple = person.marital_unit("is_couple_inferred_from_ages", period) & (
        (years_apart >= PARENT_AGE_GAP) | siblings
    )
    married_to_parent = (spouse >= 0) & parent[spouse] & ~not_parent & ~not_a_couple
    # Without a child, the unit is the pregnant person alone (MPP 82-836.1).
    belongs = where(
        person.spm_unit.any(child),
        parent | married_to_parent,
        person("is_pregnant", period),
    )
    return adult, belongs, presumed & candidate
