from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class is_in_medicaid_medically_needy_category(Variable):
    value_type = bool
    entity = Person
    label = "In Medicaid medically needy category"
    documentation = "Whether this person is in a Medicaid category for which there is a medically needy pathway."
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.301#p-435.301(b)",
        "https://www.ecfr.gov/current/title-42/section-435.308",
        "https://www.ecfr.gov/current/title-42/section-435.310",
        "https://www.ecfr.gov/current/title-42/section-435.4",
        "https://www.ecfr.gov/current/title-42/section-435.322",
        "https://www.ecfr.gov/current/title-42/section-435.324",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_16",
        "https://www.kff.org/report-section/medicaid-financial-eligibility-for-seniors-and-people-with-disabilities-findings-from-a-50-state-survey-appendix-tables/",
    )

    def formula(person, period, parameters):
        mn = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        state = person.household("state_code_str", period)
        age = person("age", period)
        # 42 CFR 435.301(b)(1)(ii) requires coverage of children under 18;
        # 42 CFR 435.308 lets a state cover every child up to 19, 20 or 21.
        # Classes a state covers to a higher age (foster care, subsidized
        # adoption, institutions, 18-year-old students) are not modeled.
        is_child = age < mn.child.age_limit[state]
        # The disabled flag follows KFF's "people with disabilities", which
        # includes blind people; federal rules list blind (42 CFR 435.322)
        # and disabled (42 CFR 435.324) as parallel medically needy groups.
        is_blind_or_disabled = any_(person, period, ["is_blind", "is_ssi_disabled"])
        is_senior = age >= aged_threshold
        # 42 CFR 435.301(b)(1)(iii) continues coverage through the postpartum
        # period for a woman who was receiving Medicaid as medically needy on
        # the day her pregnancy ended, and 42 U.S.C. 1396a(e)(16) lets a
        # state run that period to 12 months. No input records the earlier
        # coverage, so the model assumes it, as the pregnancy group does: a
        # woman inside her state's postpartum period is in the group. Her
        # coverage continues whatever changes after the pregnancy ends, but
        # the financial tests here read her current circumstances.
        is_pregnant = person("is_pregnant_for_medicaid_nfc", period)
        # 42 CFR 435.310 covers parents and other caretaker relatives of a
        # dependent child. 42 CFR 435.4 defines a dependent child as one
        # deprived of parental support by the death, absence, incapacity or
        # unemployment of a parent, unless the state plan drops that
        # requirement; the medically needy group keeps its own election.
        is_caretaker = person("is_medicaid_caretaker_of_dependent_child", period)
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
        is_deprived_child = person("is_medicaid_dependent_child", period) & (
            names_absent_parent
            | (has_unmarried_filer & ~lives_with_both_parents)
            | filer_meets_ground
            | linked_parent_meets_ground
        )
        cares_for_deprived_child = person.tax_unit.any(is_deprived_child)
        requires_deprivation = caretaker.requires_deprivation[state].astype(bool)
        is_parent = is_caretaker & (~requires_deprivation | cares_for_deprived_child)
        categories = [mn.child.child, mn.disabled, mn.parent, mn.pregnant, mn.senior]
        category_covered = [parameter[state] > 0 for parameter in categories]
        in_category = [
            is_child,
            is_blind_or_disabled,
            is_parent,
            is_pregnant,
            is_senior,
        ]
        return np.logical_or.reduce(
            [
                person_in_category & category_is_covered
                for person_in_category, category_is_covered in zip(
                    in_category, category_covered
                )
            ]
        )
