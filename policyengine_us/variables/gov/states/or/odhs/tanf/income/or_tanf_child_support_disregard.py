from policyengine_us.model_api import *


class or_tanf_child_support_disregard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF child support disregard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ch461rules.odhs.oregon.gov/rules/461-001-0000.pdf#page=5",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0080.pdf#page=1",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        child_support_received = add(spm_unit, period, ["child_support_received"])
        person = spm_unit.members
        year = period.this_year
        age = person("age", year)
        full_time_secondary_student = person("is_full_time_student", year) & person(
            "is_in_secondary_school", year
        )
        ages = p.age_threshold
        age_limit = where(
            full_time_secondary_student, ages.secondary_student, ages.minor_child
        )
        num_children = spm_unit.sum(age < age_limit)
        disregard = p.income.child_support_disregard
        max_disregard_by_children = num_children * disregard.per_child
        max_disregard = min_(max_disregard_by_children, disregard.max)
        return min_(child_support_received, max_disregard)
