from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)

# A modelling choice, not a rule of the manual: from this many years below the head's
# age, someone whom no entry calls the spouse can be the head's grown child.
GROWN_CHILD_AGE_GAP = 15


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
        "name the parents. Without ids, the only adult or married couple in the "
        "child's tax unit counts as the parents. Two unmarried parents need ids. If "
        "only their ages suggest a couple, someone at least 15 years younger than the "
        "tax unit's head can be a grown child, so that unit counts another adult too."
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
        not_parent = person(
            "is_parent_or_grandparent_of_filer_or_spouse", period
        ) | person("is_grandparent_raising_grandchild", period)
        with_child = person.tax_unit.any(parent_unknown)
        nobody_with_child = ~person.spm_unit.any(adult & with_child)
        candidate = adult & ~not_parent & (with_child | nobody_with_child)
        oldest = person.get_rank(spm_unit, -age, candidate) == 0
        presumed = person.spm_unit.any(parent_unknown) & ~person.spm_unit.any(parent)
        parent = parent | (presumed & oldest)

        spouse = person("ssi_co_resident_spouse_index", period)
        # Someone much younger than the head can be a grown child instead of a spouse.
        head = person("is_tax_unit_head", period)
        years_below_head = where(head, age - age[spouse], age[spouse] - age)
        can_be_grown_child = person.marital_unit(
            "is_couple_inferred_from_ages", period
        ) & (years_below_head >= GROWN_CHILD_AGE_GAP)
        married_to_parent = (
            (spouse >= 0) & parent[spouse] & ~not_parent & ~can_be_grown_child
        )
        # Without a child, the unit is the pregnant person alone (MPP 82-836.1).
        belongs = where(
            person.spm_unit.any(child),
            parent | married_to_parent,
            person("is_pregnant", period),
        )
        is_member = person("ca_tanf_is_assistance_unit_member", period)
        return spm_unit.any(adult & (is_member | (presumed & candidate)) & ~belongs)
