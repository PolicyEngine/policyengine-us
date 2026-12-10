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
        age = person("monthly_age", period)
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
        paired_with_spouse = (
            (couple_size == 2)
            & (marital_unit.min(household_id) == marital_unit.max(household_id))
            & ~marital_unit.any(is_separated)
        )

        # A married family with two unpaired, co-resident adults identifies
        # the couple even when their tax units leave them unpaired.
        family = person.family
        adult = age >= ages.minor_child
        married_family_couple = (
            adult
            & family("is_married", year)
            & (family.sum(adult) == 2)
            & family.all(~adult | (couple_size == 1))
            & (
                family.min(where(adult, household_id, np.inf))
                == family.max(where(adult, household_id, -np.inf))
            )
            & ~family.any(adult & is_separated)
        )
        lives_with_spouse = paired_with_spouse | married_family_couple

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

        support = max_(person("child_support_received", period), 0)
        disregard = p.income.child_support_disregard
        direct_disregard = spm_unit.sum(
            where(eligible_recipient, min_(support, disregard.per_child), 0)
        )

        # Older caretakers can report support on behalf of children. When
        # the reporting record has no recipient, fill the remaining caps
        # in the SPM unit. Use tax-unit roles and paired spouses to infer
        # other caretakers. Secondary students can report their own support.
        tax_unit_caretaker = (
            (person("is_tax_unit_head_or_spouse", year) | paired_with_spouse)
            & person.tax_unit.any(eligible_recipient)
            & ~full_time_secondary_student
        )
        caretaker_payee = (age >= ages.secondary_student) & (
            is_caretaker | tax_unit_caretaker
        )
        caretaker_support = spm_unit.sum(where(caretaker_payee, support, 0))
        remaining_caps = (
            disregard.per_child * spm_unit.sum(eligible_recipient) - direct_disregard
        )
        return min_(
            direct_disregard + min_(caretaker_support, remaining_caps),
            disregard.max,
        )
