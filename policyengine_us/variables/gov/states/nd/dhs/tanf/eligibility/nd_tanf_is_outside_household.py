from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    may_be_unnamed_parent,
    spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def is_outside_by_ids(person, period):
    """The people outside, before nd_tanf_budgets_stepfamily looks at the whole unit."""
    year = period.this_year
    spm_unit = person.spm_unit
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    is_child = qualifies & ~is_caretaker
    needy = is_child & person("nd_tanf_meets_deprivation_requirement", period)
    parent = is_caretaker & (linked_child_count(person, year, needy) > 0)
    spouse = spouse_index(person, period)

    # Either every eligible child lives with a parent, or a couple of relatives
    # raise children without a parent at home.
    first, second = co_resident_parent_indices(person, year)
    with_parent = ((first >= 0) & is_caretaker[first]) | (
        (second >= 0) & is_caretaker[second]
    )
    parents_raise_them = ~spm_unit.any(needy & ~with_parent)
    relatives_raise_them = ~spm_unit.any(needy & ((first >= 0) | (second >= 0)))

    # Every child has two ids, or a child names this person as a parent and no eligible
    # child's empty second id can stand for them. A child count above the number of
    # children who name this person speaks against leaving them out too.
    ssi = person("nd_tanf_receives_ssi", period)
    eligible_child = where(spm_unit.any(needy & ~ssi), needy & ~ssi, needy)
    both_ids = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    named = linked_child_count(person, year)
    ids_are_complete = (
        ~spm_unit.any(is_child & ~has_parent_ids(person, year))
        & (
            ~spm_unit.any(is_child & ~both_ids)
            | ((named > 0) & ~may_be_unnamed_parent(person, period, eligible_child))
        )
        & (person("own_children_in_household", year) <= named)
    )
    # For a child on SSI beside a child who isn't deprived, the manual pays the parent
    # (400-19-45-05) and the code doesn't (N.D.A.C. 75-02-01.2-01(6)(c)).
    settled = spm_unit.any(needy & ~ssi) | ~spm_unit.any(is_child & ~needy)
    return (
        is_caretaker
        & ~qualifies
        & ~parent
        & ~((spouse >= 0) & parent[spouse])
        & spm_unit.any(needy)
        & (parents_raise_them | (relatives_raise_them & (spouse >= 0)))
        & ids_are_complete
        & settled
    )


class nd_tanf_is_outside_household(Variable):
    value_type = bool
    entity = Person
    label = "Caretaker outside the North Dakota TANF household"
    documentation = (
        "The head or spouse of a tax unit who is neither a parent of an eligible "
        "child at home nor that parent's spouse: for example a parent's unmarried "
        "partner, whose only child at home has two able parents there, or a grown "
        "child with a return of their own. A couple of relatives who raise a child "
        "without a parent at home are outside too. The person's needs, income, assets "
        "and support paid stay out. Only parent ids show this. Enter two for every "
        "child: an id that names nobody at home shows a parent who lives elsewhere. "
        "The person stays in if an eligible child has only one id and the ids don't "
        "rule out that the person is the other parent, or if "
        "own_children_in_household is higher than the number of children who name "
        "the person. See nd_tanf_budgets_stepfamily for the homes in which nobody is "
        "left out."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_05.htm",
        # N.D.A.C. 75-02-01.2-37(2) and -63(1), PDF pages 29, 42
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=29",
    )

    def formula(person, period, parameters):
        return is_outside_by_ids(person, period) & person.spm_unit(
            "nd_tanf_budgets_stepfamily", period
        )
