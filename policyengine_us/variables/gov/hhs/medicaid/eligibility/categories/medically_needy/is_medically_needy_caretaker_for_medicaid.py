from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    has_utah_parent_test,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_step_parent_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def family_spenddown_caretaker(person, period):
    """A claimed child must live with the filer. Parent links can span returns."""
    child = person("is_medicaid_dependent_child", period)
    named = linked_child_count(person, period, child) > 0
    unit = person.tax_unit.reference_entity.members_entity_id
    resident = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        resident = resident | ((member >= 0) & child[member] & (unit[member] == unit))
    caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
    if has_input_for_period(
        person.simulation, "is_medicaid_caretaker_of_dependent_child", period
    ):
        # A parental link can establish deprivation even if the parent
        # reports that they do not provide care. For a partial report,
        # keep the parent proxy on rows padded with false by Core.
        entered = person("medicaid_family_caretaker_entered", period)
        if not entered.any() or entered.all():
            return caretaker
        # For an unanswered row, a filer with a resident dependent
        # child qualifies under the same proxy as a named parent.
        filer = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        return where(entered, caretaker, named | (resident & filer))
    return named | (resident & caretaker)


class is_medically_needy_caretaker_for_medicaid(Variable):
    entity = Person
    value_type = bool
    label = "Caretaker meets the medically needy deprivation requirement"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.310",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://hcopub.dhs.state.mn.us/epm/2_2_3_6.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345_Parents_and_Caretaker_Relatives_Category.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-1_Age_of_a_Dependent_Child_for_Family_Medicaid_.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345-2_Deprivation_of_Support.htm",
    )

    def formula(person, period, parameters):
        mn = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        state = person.household("state_code_str", period)
        age = person("age", period)
        # 42 CFR 435.310 covers parents and other caretaker relatives of a
        # dependent child. 42 CFR 435.4 defines a dependent child as one
        # deprived of parental support by the death, absence, incapacity or
        # unemployment of a parent, unless the state plan drops that
        # requirement; the medically needy group keeps its own election.
        is_caretaker = family_spenddown_caretaker(person, period)
        caretaker = mn.caretaker_relative
        deprivation = caretaker.deprivation
        # A parent reported as disabled or blind counts as incapacitated.
        is_incapacitated = any_(
            person, period, ["is_disabled", "is_blind", "is_ssi_disabled"]
        )
        # N.D.A.C. 75-02-02.1-15(2) sets the age in North Dakota's own rule,
        # apart from the SSI aged threshold.
        counts_aged_parent = deprivation.aged_parent[state].astype(bool)
        is_aged_parent = age >= deprivation.aged_parent_age
        counts_unemployed_parent = deprivation.unemployed_parent[state].astype(bool)
        # The hours test covers the hours a parent works or expects to work
        # in the month, and paid leave counts as work. Usual weekly hours
        # stand for that month; the hours of one reference week would count
        # a parent on a week of paid leave as unemployed. The input defaults
        # to zero, so a parent with no hours reported counts as unemployed.
        monthly_hours = (
            person("weekly_hours_worked", period) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        )
        works_under_hours_limit = monthly_hours < deprivation.unemployed_parent_hours
        parent_meets_ground = (
            is_incapacitated
            | (counts_aged_parent & is_aged_parent)
            | (counts_unemployed_parent & works_under_hours_limit)
        )
        # A child's parents are the tax unit's head and spouse and any
        # parent the child's parent ids name in the household, who may file
        # separately from the child. Without parent ids the head and spouse
        # are the only parents the model sees: a couple who are not the
        # child's parents, such as grandparents, count as its parents, and
        # a parent who lives with the child but files apart is not seen.
        is_filer = person("is_tax_unit_head_or_spouse", period)
        filer_meets_ground = person.tax_unit.any(is_filer & parent_meets_ground)
        first_parent, second_parent = co_resident_parent_indices(person, period)
        has_first_parent = first_parent >= 0
        has_second_parent = second_parent >= 0
        # An unresolved parent slot is -1, which numpy reads as the last
        # row, so each lookup is masked by its own slot.
        linked_parent_meets_ground = (
            has_first_parent & parent_meets_ground[first_parent]
        ) | (has_second_parent & parent_meets_ground[second_parent])
        # A parent id that names nobody in the household names a parent who
        # lives elsewhere or has died. A second id that repeats the first
        # names no second parent.
        parent_1_id = person("parent_1_id", period)
        parent_2_id = person("parent_2_id", period)
        names_absent_parent = ((parent_1_id != 0) & ~has_first_parent) | (
            (parent_2_id != 0) & (parent_2_id != parent_1_id) & ~has_second_parent
        )
        # Without such an id, an unmarried filer stands for a child whose
        # other parent is absent or deceased, unless the child's parent ids
        # name two parents in the household.
        has_unmarried_filer = person.tax_unit.any(
            person("is_single_parent_household", period)
        )
        lives_with_both_parents = has_first_parent & has_second_parent
        dependent_child = person("is_medicaid_dependent_child", period)
        is_deprived_child = dependent_child & (
            names_absent_parent
            | (has_unmarried_filer & ~lives_with_both_parents)
            | filer_meets_ground
            | linked_parent_meets_ground
        )
        # The child can name a co-resident parent on another return.
        # Only a filer can use their own return as a proxy. A dependent
        # parent needs the link to the child who meets the test.
        caretaker_filer = is_filer & ~person("is_tax_unit_dependent", period)
        cares_for_deprived_child = (
            caretaker_filer & person.tax_unit.any(is_deprived_child)
        ) | (linked_child_count(person, period, is_deprived_child) > 0)
        requires_deprivation = caretaker.requires_deprivation[state].astype(bool)
        is_parent = is_caretaker & (~requires_deprivation | cares_for_deprived_child)
        if ((state == "MN") & is_parent).any():
            # MN EPM 2.2.3.6. A stepparent cannot qualify through a child
            # whose natural or adoptive parent lives in the home. Preserve
            # the caretaker basis for a different child, including a linked
            # child on another return.
            step = medicaid_step_parent_index(person, period)
            unit = person.tax_unit.reference_entity.members_entity_id
            same_return = dependent_child & (step >= 0) & (unit[step] == unit)
            stepchildren = np.bincount(step[same_return], minlength=person.count)
            only_stepchildren = (
                (stepchildren > 0)
                & (stepchildren == person.tax_unit.sum(dependent_child))
                & (linked_child_count(person, period, dependent_child) == 0)
            )
            is_parent = is_parent & ~((state == "MN") & only_stepchildren)
        ut = (state == "UT") & counts_unemployed_parent & requires_deprivation
        if ut.any() and has_utah_parent_test(period, parameters):
            # Utah 345 A and B use the same dependent-child test for
            # the regular parent and family medically needy groups.
            eligible = np.zeros(person.count, dtype=bool)
            for month in period.get_subperiods(MONTH):
                eligible |= person("ut_medicaid_deprived_child_parent", month)
            is_parent = where(ut, eligible, is_parent)
        return is_parent & mn.parent[state].astype(bool)
