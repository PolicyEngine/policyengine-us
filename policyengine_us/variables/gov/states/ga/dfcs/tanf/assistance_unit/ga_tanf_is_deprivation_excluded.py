from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    both_parents_home,
    child_parents,
    is_parent_of,
    is_second_parent_of,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _beside_named_parents(person, period, parameters, child):
    """Return excluded adults and children whose named stepparent is excluded.

    An id that resolves to nobody in the home names a parent who lives
    elsewhere, and 0 means unknown.
    """
    year = period.this_year
    home = person.spm_unit
    unit = home.reference_entity.members_entity_id
    age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    minor = person("age_in_month", period) < age_limit.non_student
    dependent_child = child & person("ga_tanf_child_age_eligible", period)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    both_named = (first != 0) & (second != 0) & (first != second)
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)

    parent = person.filled_array(False)
    has_parent = person.filled_array(False)
    # Chart 1205.1 and Section 1622. For a married pair named on a
    # one-parent child, the second id is the stepparent. Keep that adult
    # if another child names them as their own parent.
    first_row, second_row = co_resident_parent_indices(person, year)
    marriage = person.marital_unit.reference_entity.members_entity_id
    step = (
        both_named
        & (first_row >= 0)
        & (second_row >= 0)
        & (unit[first_row] == unit)
        & (unit[second_row] == unit)
        & ~receives_ssi[first_row]
        & (marriage[first_row] == marriage[second_row])
        & (person.marital_unit.nb_persons()[first_row] == 2)
        & ~both_parents_home(person, year)
    )
    for row in (first_row, where(step, -1, second_row)):
        here = dependent_child & (row >= 0) & (unit[row] == unit)
        parent[row[here]] = True
        has_parent |= here & ~receives_ssi[row]
    settled = (
        home.any(dependent_child)
        & ~home.any((dependent_child | minor) & ~both_named)
        & ~home.any(dependent_child & ~has_parent)
    )

    # A pregnant woman can have a case of her own. A stepparent beside a
    # parent who fails the citizenship rule keeps the previous treatment.
    counted = person("current_pregnancies", year) > 0
    unreported = ~has_entry(person, "current_pregnancies", year) & person(
        "is_pregnant", year
    )
    named_step = person.filled_array(False)
    named_step[second_row[dependent_child & step]] = True
    status = person("ga_tanf_immigration_status_eligible_person", period)
    couple = person.marital_unit
    open_case = (
        couple.any(counted)
        | (couple.any(named_step) & couple.any(unreported))
        | couple.any(parent & ~status)
    )
    excluded = settled & ~child & ~minor & ~parent & ~open_case
    return excluded, dependent_child & step & excluded[second_row]


class ga_tanf_is_deprivation_excluded(Variable):
    value_type = bool
    entity = Person
    label = (
        "Left out of the Georgia TANF unit because of the deprivation or parent rules"
    )
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1622/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1624/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        year = period.this_year
        child = person("ga_tanf_is_child", period)
        dependent_child = child & person("ga_tanf_child_age_eligible", period)
        deprived = person("ga_tanf_is_deprived_child", period)
        # Section 1205 leaves out "a child who is not deprived". When no
        # child is deprived, ga_tanf_deprivation_eligible denies the family
        # and nobody is singled out.
        not_deprived = dependent_child & ~deprived & person.spm_unit.any(deprived)
        # Chart 1205.1 includes both parents "if the mutual child is
        # deprived". Otherwise the other parent is a stepparent or an
        # unmarried partner. A minor parent stays in with her own child.
        # A second parent no entry names stays in with a deprived child on
        # their own return for whom no parent is known.
        parent_known = np.logical_or.reduce(
            [is_parent for _, is_parent in child_parents(person, year)]
        )
        own_child = person("is_tax_unit_head", year) & person.tax_unit.any(
            deprived & ~parent_known
        )
        left_out = not_deprived | (
            ~child
            & (
                is_parent_of(person, year, not_deprived)
                | (is_second_parent_of(person, year, not_deprived) & ~own_child)
            )
        )
        excluded, _ = _beside_named_parents(person, period, parameters, child)
        return (
            left_out
            & ~is_parent_of(person, year, deprived)
            & ~is_second_parent_of(person, year, deprived)
        ) | excluded
