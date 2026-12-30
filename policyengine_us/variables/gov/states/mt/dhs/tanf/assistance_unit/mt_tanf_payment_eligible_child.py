from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


def _is_unrelated_child(person, period, parameters, eligible_child):
    """Children whom manual 201-1 leaves out as unrelated members.

    An entry of false for is_related_to_head_or_spouse says so. A parent id
    shared with a related child shows a half-sibling, who belongs to the
    unit, and a parent at home can bring a family of their own.
    """
    year = period.this_year
    related = person("is_related_to_head_or_spouse", year)
    unrelated = eligible_child & ~related
    if not np.any(unrelated):
        return unrelated
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    for member in group_member_indices(person.spm_unit):
        own_child = (member >= 0) & eligible_child[member] & related[member]
        for parent in (first, second):
            shared = (parent == first[member]) | (parent == second[member])
            unrelated = unrelated & ~(own_child & (parent != 0) & shared)
    for parent in co_resident_parent_indices(person, year):
        unrelated = unrelated & (parent < 0)
    is_parent = person("is_parent", year) | (linked_child_count(person, year) > 0)
    # The model still counts this child's own income for the family. With
    # income the child therefore keeps counting in the size as well.
    sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
    names = list(sources.earned) + list(sources.unearned) + ["survivor_benefits"]
    has_income = add(person, period, names) != 0
    return unrelated & ~is_parent & ~has_income


class mt_tanf_payment_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for Montana Temporary Assistance for Needy Families (TANF) payment"
    documentation = (
        "From July 2021, a child with is_related_to_head_or_spouse set to false "
        "is generally excluded from the assistance unit. A child who shares "
        "a parent ID with a related child stays in the unit."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF201107012021.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        eligible_child = person("mt_tanf_eligible_child", period)
        eligible_requirements = person("mt_tanf_payment_eligible_requirements", period)
        return eligible_child & eligible_requirements

    def formula_2021_07_01(person, period, parameters):
        # Manual 201-1 in this edition took effect on July 1, 2021.
        eligible_child = person("mt_tanf_eligible_child", period)
        eligible_requirements = person("mt_tanf_payment_eligible_requirements", period)
        unrelated = _is_unrelated_child(person, period, parameters, eligible_child)
        return eligible_child & eligible_requirements & ~unrelated
