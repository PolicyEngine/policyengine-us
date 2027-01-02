from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
    family_ties,
    is_unit_member,
    on_ssi,
    own_total,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


def _parents_farm_profit(person, period):
    year = period.this_year
    child = person("de_tanf_is_dependent_child", period)
    adult = ~child & ~person("is_grandparent_raising_grandchild", year)
    age = person("age_in_month", period)
    possible, _, paired_with_parent = family_ties(person, period, age)
    # Omitted marital units can pair a parent with a grown child or sibling.
    couple = ~person.marital_unit.any(paired_with_parent)
    indices = np.arange(person.count)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    inferred = person.marital_unit("is_couple_inferred_from_ages", year)
    linked = linked_child_count(person, year, child) > 0
    own = person("own_children_in_household", year)
    entered = reported(person, "own_children_in_household", year)
    parent_answer = reported(person, "is_parent", year)
    is_parent = person("is_parent", year)
    ruled_out = parent_answer & ~is_parent
    declared_parent = parent_answer & is_parent
    # A count can refer to a grown child who is the children's parent.
    grown = linked_child_count(person, year, ~child)
    identified = adult & (linked | (own > grown))
    nonparent = ruled_out | (entered & (own == 0))
    # A marriage answer counts here only when everybody else in the
    # reporting unit is a dependent child. Beside a grown one it's ignored.
    # A calculated answer can reflect
    # the very same age pairing we are trying to check.
    marriages = []
    for unit, name in (
        (person.spm_unit.reference_entity, "spm_unit_is_married"),
        (person.tax_unit.reference_entity, "tax_unit_married"),
    ):
        answer = reported(unit, name, year)
        if np.any(answer):
            married = answer & unit(name, year) & (unit.sum(~child) == 2)
            ids = unit.members_entity_id
            marriages.append((ids, married[ids]))
    for other in group_member_indices(person.marital_unit):
        shares_parent = (
            (parent_1 != 0)
            & ((parent_1 == parent_1[other]) | (parent_1 == parent_2[other]))
        ) | (
            (parent_2 != 0)
            & ((parent_2 == parent_1[other]) | (parent_2 == parent_2[other]))
        )
        separate = (
            inferred
            & ~declared_parent
            & (other >= 0)
            & (other != indices)
            & shares_parent
            & (identified[other] | nonparent)
        )
        # Spouses and co-parents can share a stepparent.
        for ids, married in marriages:
            separate &= ~(married & ~child & ~child[other] & (ids == ids[other]))
        couple &= ~separate
    marital_unit = person.marital_unit.reference_entity.members_entity_id
    has_ids = has_parent_ids(person, year)
    names_two = (parent_1 != 0) & (parent_2 != 0)
    open_slot = person.spm_unit.any(child & ~names_two)
    candidate = adult & (
        linked | (~ruled_out & ((own > grown) | (possible & ~entered)))
    )
    other_parent = np.zeros(person.count, dtype=bool)
    possible_grown = np.zeros(person.count, dtype=int)
    for other in group_member_indices(person.spm_unit):
        outside_couple = (marital_unit != marital_unit[other]) | (
            ~couple & (other != indices)
        )
        alternative = (other >= 0) & outside_couple & candidate[other]
        other_parent |= alternative
        possible_grown += (
            alternative & (age - age[other] >= PARENT_AGE_GAP) & ~has_ids[other]
        )
    # A return alone cannot override an entered zero or settle which of
    # several unrelated adults is the parent.
    fallback = (
        person("is_tax_unit_head_or_spouse", year)
        & person.tax_unit.any(child & ~has_ids)
        & ~entered
        & ~other_parent
    )
    counted = open_slot & (own > grown + possible_grown)
    parent = adult & (linked | (~ruled_out & (counted | fallback)))
    # DSSM 4006(4): the income of a person on SSI doesn't count.
    counts = (parent | (adult & couple & person.marital_unit.any(parent))) & ~on_ssi(
        person, period
    )
    # Schedule F is already net of expenses. Losses cannot offset other earnings.
    return where(counts, max_(person("farm_operations_income", period), 0), 0)


class de_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross earned income per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        # DSSM 4004.1(2): self-employment proceeds less business expenses.
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=9",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/Delaware-TANF-State-Plan-2023-2026.pdf#page=6",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/tanf_ffy2012_stateplan.pdf#page=5",
        # DSSM 4006(4) and the State Plan's section on computing the benefit
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=14",
    )

    def formula(person, period, parameters):
        # Dependent children's earnings don't count, whether or not they attend
        # school. Neither do the earnings of a person outside the unit: DSSM
        # 4006(4) leaves out an SSI recipient's income, and the State Plan uses
        # the income "for the assistance unit".
        is_child = person("de_tanf_is_dependent_child", period)
        is_member = is_unit_member(person, period, parameters)
        counts = is_member & ~is_child
        total = own_total(person, "tanf_gross_earned_income", period, parameters)
        if period.start >= (2011, 10, 1):
            complete = reported(person, "tanf_gross_earned_income", period)
            total = total + where(complete, 0, _parents_farm_profit(person, period))
        return where(counts, total, 0)
