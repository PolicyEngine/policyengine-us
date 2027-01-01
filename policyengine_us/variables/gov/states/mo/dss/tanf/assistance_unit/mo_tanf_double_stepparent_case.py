from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dss.tanf.assistance_unit._mo_tanf_parent_links import (
    established_parent_indices,
    parents_of,
)


class mo_tanf_double_stepparent_case(Variable):
    value_type = int
    entity = Person
    label = "Missouri TANF case number for double stepparents"
    documentation = (
        "One or two for a parent and their children in separate cases within "
        "one SPM unit. Zero for everyone outside such a pair of cases."
    )
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/",
    )

    def formula(person, period, parameters):
        unit = person.spm_unit
        group = unit.reference_entity.members_entity_id
        # Without two linked spouses there is no second budget to build.
        # Avoid asking for annual parent eligibility in those households.
        left, right = established_parent_indices(person, period)
        linked = ((left >= 0) & (group[left] == group)) | (
            (right >= 0) & (group[right] == group)
        )
        if not np.any(unit.sum(linked) >= 2):
            return np.zeros(person.count, dtype=int)
        dependent = person("mo_tanf_dependent_child", period)
        child = dependent & person("mo_tanf_immigration_status_eligible", period)
        parent = parents_of(person, period, child, group)
        # Each parent must be the other's spouse and have their own case.
        couple = parent & (person.marital_unit.sum(parent) == 2)
        if not np.any(couple):
            return np.zeros(person.count, dtype=int)
        valid = (
            ~dependent
            & person("mo_tanf_is_parent_of_dependent_child", period.this_year)
            & (
                person("mo_tanf_is_assistance_unit_member", period)
                | person("mo_tanf_receives_excluding_benefit", period)
            )
        )
        rows = np.arange(person.count)
        first = person.marital_unit.value_nth_person(0, rows)
        second = person.marital_unit.value_nth_person(1, rows, default=-1)
        paired = couple & valid & (group[first] == group[second])
        split = (unit.sum(parent) == 2) & (unit.sum(paired) == 2)
        if not np.any(split):
            return np.zeros(person.count, dtype=int)

        # A shared child (the Jones example) or a child without a link
        # to either spouse prevents assigning two distinct budgets.
        case = where(paired, where(first == rows, 1, 2), 0)
        a = where((left >= 0) & (group[left] == group), case[left], 0)
        b = where((right >= 0) & (group[right] == group), case[right], 0)
        split &= ~unit.any(child & ((a > 0) == (b > 0)))
        # A pooled net care bill can affect the earned income deduction.
        # Keep the original budget if its allocation is unknown.
        bill = unit("childcare_expenses", period)
        charges = person("pre_subsidy_childcare_expenses", period)
        itemized = unit.sum(charges * child)
        split &= (
            (bill == 0)
            | (round_to_cents(itemized) == round_to_cents(bill))
            | ~unit.any(person("mo_tanf_gross_earned_income_person", period) > 0)
        )
        return where(split, where(child, a + b, case), 0)
