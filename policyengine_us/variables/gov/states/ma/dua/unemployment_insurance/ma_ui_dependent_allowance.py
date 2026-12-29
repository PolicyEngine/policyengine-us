from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class ma_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151a/Section29",
        "https://malegislature.gov/Laws/SessionLaws/Acts/2020/Chapter81",
        "https://www.mass.gov/info-details/how-unemployment-insurance-benefits-are-determined",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance.dependents
        age = person("age", period)
        student = person("is_full_time_student", period)
        unable_to_earn = person("is_permanently_and_totally_disabled", period)
        qualifying_child = (
            (age < p.child_age_limit)
            | ((age < p.student_age_limit) & student)
            | unable_to_earn
        )

        # Assign each child once. When two parents are present, use their
        # base-period wages as a proxy for who mainly supported the child.
        wages = person("ma_ui_base_period_wages", period)
        first, second = co_resident_parent_indices(person, period)
        prefer_second = (second >= 0) & ((first < 0) | (wages[second] > wages[first]))
        linked_supporter = where(prefer_second, second, first)
        linked_count = np.bincount(
            linked_supporter[qualifying_child & (linked_supporter >= 0)],
            minlength=person.count,
        )

        # Without parent links, use dependent and filer roles to approximate
        # the relationship. Equal wages give priority to the tax-unit head.
        tax_unit = person.tax_unit
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        head_wages = tax_unit.sum(where(is_head, wages, 0))
        spouse_wages = tax_unit.sum(where(is_spouse, wages, 0))
        has_spouse = tax_unit.any(is_spouse)
        head_supports = ~has_spouse | (head_wages >= spouse_wages)
        fallback_supporter = where(head_supports, is_head, is_spouse)
        # Under § 29(c), a spouse's parent is not a child even if younger
        # than the older filer. Keep the age proxy when kinship is unknown.
        filer_age = tax_unit.max(where(is_head | is_spouse, age, 0))
        unlinked_count = tax_unit.sum(
            qualifying_child
            & ~fails_child_relationship_test(person, period)
            & (age < filer_age)
            & ~has_parent_ids(person, period)
            & person("is_tax_unit_dependent", period)
        )
        count = linked_count + where(fallback_supporter, unlinked_count, 0)

        return where(
            person("ma_ui_monetarily_eligible", period), count * p.weekly_amount, 0
        )
