from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    may_be_unnamed_parent,
    second_parent_is_open,
    spouse_index,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_meets_deprivation_requirement import (
    entered_left_out_child,
    is_grandchild_by_entry,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def _entered(person, name, month):
    """Distinguish an explicit false from Core's zero for a missing row."""
    simulation = person.simulation
    if not has_input_for_period(simulation, name, month):
        return person.filled_array(False)
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    people = situation.get("people", {})
    if not people or not any(name in row for row in people.values()):
        # A full array supplied directly to the simulation.
        return person.filled_array(True)
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )
    mask = []
    for row in people.values():
        entry = row.get(name)
        if not isinstance(entry, dict):
            entry = {default: entry}
        mask.append(
            any(
                key is not None and value is not None and to_period(key).contains(month)
                for key, value in entry.items()
            )
        )
    return np.resize(mask, person.count)


def early_budget(person, period, parameters):
    """Keep the family together all year if any required answer is missing."""
    ready = person.filled_array(True)
    simulation = person.simulation
    for month in period.this_year.get_subperiods(MONTH):
        # Both deprivation and the budget formula need the ND aged-parent
        # parameter. Never call either formula to fill an early gap.
        if not has_input_for_period(simulation, "nd_tanf_budgets_stepfamily", month):
            return person.filled_array(False)
        ready = ready & person.spm_unit("nd_tanf_budgets_stepfamily", month)
        complete = _entered(person, "nd_tanf_meets_deprivation_requirement", month)
        complete &= _entered(person, "nd_tanf_is_caretaker", month)
        if (
            parameters.gov.hhs.tanf.cash.eligibility.age_limit.non_student(month)
            is None
        ):
            complete &= _entered(person, "is_person_demographic_tanf_eligible", month)
        ready = ready & ~person.spm_unit.any(~complete)
        if not np.any(ready):
            break
    return ready


def early_demographics(person, period, parameters):
    name = "is_person_demographic_tanf_eligible"
    eligible = person(name, period)
    if has_input_for_period(person.simulation, name, period) and (
        parameters.gov.hhs.tanf.cash.eligibility.age_limit.non_student(period)
        is not None
    ):
        # An entry in one home suppresses the federal formula in every home.
        entered = _entered(person, name, period)
        if not np.all(entered):
            limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
            student = person("is_in_secondary_school", period)
            limit = where(student, limits.student, limits.non_student)
            inferred = (person("age", period.this_year) < limit) | person(
                "is_pregnant", period
            )
            return where(entered, eligible, inferred)
    return eligible


def is_outside_by_ids(person, period, qualifies=None):
    """The people outside, before nd_tanf_budgets_stepfamily looks at the whole unit."""
    year = period.this_year
    spm_unit = person.spm_unit
    is_caretaker = person("nd_tanf_is_caretaker", period)
    if qualifies is None:
        qualifies = person("is_person_demographic_tanf_eligible", period)
    is_child = qualifies & ~is_caretaker
    needy = is_child & person("nd_tanf_meets_deprivation_requirement", period)
    # Beside a child of both who is entered as left out, another child without ids can
    # only be a child of the one caretaker on the return.
    left_out = entered_left_out_child(person, period)
    presumed = (
        needy
        & ~has_parent_ids(person, year)
        & spm_unit.any(left_out)
        & (person.tax_unit.sum(is_caretaker) == 1)
    )
    parent = is_caretaker & (
        (linked_child_count(person, year, needy) > 0) | person.tax_unit.any(presumed)
    )
    spouse = spouse_index(person, period)

    # Either every eligible child lives with a parent, or a couple of relatives
    # raise children without a parent at home.
    first, second = co_resident_parent_indices(person, year)
    with_parent = (
        ((first >= 0) & is_caretaker[first])
        | ((second >= 0) & is_caretaker[second])
        | presumed
    )
    ssi = person("nd_tanf_receives_ssi", period)
    eligible_child = where(spm_unit.any(needy & ~ssi), needy & ~ssi, needy)
    parents_raise_them = ~spm_unit.any(eligible_child & ~with_parent)
    relatives_raise_them = ~spm_unit.any(needy & ((first >= 0) | (second >= 0)))

    # Every eligible child has two ids, or a child names this person as a parent and no
    # eligible child's empty second id can stand for them. An entry can stand for an id.
    # A child count above the number of children who name this person speaks against
    # leaving them out too. A left-out child without two ids can be one of them.
    open_child = second_parent_is_open(person, period, eligible_child) & ~presumed
    named = linked_child_count(person, year)
    # Whose child one on SSI is, beside an eligible child, doesn't matter here.
    settled_by_entry = (
        left_out
        | presumed
        | (ssi & spm_unit.any(needy & ~ssi))
        | is_grandchild_by_entry(person, period)
    )
    both_ids = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    counted = named + spm_unit.sum(left_out & ~both_ids)
    ids_are_complete = (
        ~spm_unit.any(is_child & ~settled_by_entry & ~has_parent_ids(person, year))
        & (
            ~spm_unit.any(open_child)
            | ((named > 0) & ~may_be_unnamed_parent(person, period, open_child))
        )
        & (person("own_children_in_household", year) <= counted)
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
        "and support paid stay out. Enter two parent ids for every "
        "child: an id that names nobody at home shows a parent who lives elsewhere. "
        "The person stays in if an eligible child has only one id and the ids don't "
        "rule out that the person is the other parent, or if "
        "own_children_in_household is higher than the number of children who name "
        "the person. Entries can stand for ids: nd_tanf_is_left_out_child for a child "
        "of both, and is_grandparent_raising_grandchild for a couple with one child at "
        "home whose parents live elsewhere. If both caretakers' positive counts of "
        "own_children_in_household match their parent links, a child without ids "
        "can also be a relative's child. This requires no entered stepparent or "
        "left-out child and nobody else at home at least 15 years older than the "
        "child. See nd_tanf_budgets_stepfamily for the "
        "homes in which nobody is left out."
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
        if period.start.year < FIRST_MODELED_YEAR:
            budgets = early_budget(person, period, parameters)
            if not np.any(budgets):
                return budgets
            qualifies = early_demographics(person, period, parameters)
            return budgets & is_outside_by_ids(person, period, qualifies)
        return is_outside_by_ids(person, period) & person.spm_unit(
            "nd_tanf_budgets_stepfamily", period
        )
