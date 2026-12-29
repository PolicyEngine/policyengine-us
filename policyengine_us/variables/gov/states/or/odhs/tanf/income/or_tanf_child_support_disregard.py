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
        age = person("age_in_month", period)
        full_time_secondary_student = person("is_full_time_student", year) & person(
            "is_in_secondary_school", year
        )
        ages = p.age_threshold
        age_limit = where(
            full_time_secondary_student, ages.secondary_student, ages.minor_child
        )
        marital_unit = person.marital_unit
        household_id = person.household.reference_entity.members_entity_id
        is_separated = person("is_separated", year)
        couple_size = marital_unit.nb_persons()
        lives_with_spouse = (
            (couple_size == 2)
            & (marital_unit.min(household_id) == marital_unit.max(household_id))
            & ~marital_unit.any(is_separated)
        )

        is_parent = person("is_parent", year)
        caretaker_status = person("or_tanf_caretaker_relative_status", period)
        statuses = caretaker_status.possible_values
        # Co-resident parenthood estimates primary responsibility when unknown.
        is_caretaker = where(
            caretaker_status == statuses.UNKNOWN,
            is_parent,
            caretaker_status == statuses.CARETAKER,
        )
        is_emancipated = person("or_tanf_is_legally_emancipated", period)
        dependent_child = (
            (age < age_limit) & ~lives_with_spouse & ~is_caretaker & ~is_emancipated
        )
        minor_parent = (age < ages.minor_child) & is_parent
        eligible_recipient = dependent_child | minor_parent

        reported = max_(person("child_support_received", period), 0)
        allocation = person("or_tanf_support_for_person", period)
        # OAR 461-145-0080(1) attributes support to its beneficiary.
        # An allocation replaces the payee records for the entire unit.
        allocated = spm_unit.any(allocation >= 0)
        support = where(spm_unit.project(allocated), max_(allocation, 0), reported)
        disregard = p.income.child_support_disregard
        capped = spm_unit.sum(
            where(eligible_recipient, min_(support, disregard.per_child), 0)
        )
        # Older records put all support on an adult payee without naming
        # beneficiaries. Keep the minor-child limit for those records only.
        adult_payee = (
            (age >= ages.secondary_student)
            & ~full_time_secondary_student
            & (caretaker_status == statuses.UNKNOWN)
        )
        adult_only = ~spm_unit.any((reported > 0) & ~adult_payee)
        minors = spm_unit.sum(eligible_recipient & (age < ages.minor_child))
        capped = where(~allocated & adult_only, minors * disregard.per_child, capped)
        return min_(min_(capped, disregard.max), spm_unit.sum(reported))
