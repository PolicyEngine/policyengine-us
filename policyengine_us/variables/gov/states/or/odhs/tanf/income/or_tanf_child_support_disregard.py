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
        marital_unit = person.marital_unit
        household = person.household.reference_entity.members_entity_id
        lives_with_spouse = (
            (marital_unit.nb_persons() == 2)
            & (marital_unit.min(household) == marital_unit.max(household))
            & ~marital_unit.any(person("is_separated", year))
        )
        # Use co-resident parenthood as the proxy for a caretaker relative.
        is_parent = person("is_parent", year)
        dependent_child = (age < age_limit) & ~lives_with_spouse & ~is_parent
        minor_parent = (age < ages.minor_child) & is_parent

        support = person("child_support_received", period)
        disregard = p.income.child_support_disregard
        per_recipient = min_(max_(support, 0), disregard.per_child)
        return min_(
            spm_unit.sum(where(dependent_child | minor_parent, per_recipient, 0)),
            disregard.max,
        )
