from importlib import import_module

from policyengine_us.model_api import *

# The Oregon package name is a Python keyword.
caretaker_flags = import_module(
    "policyengine_us.variables.gov.states.or.odhs.tanf._caretakers"
).caretaker_flags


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
        # Retain the pooled disregard before the archived allocation rule.
        p = parameters(period).gov.states["or"].odhs.tanf
        disregard = p.income.child_support_disregard
        person = spm_unit.members
        age = person("age", period.this_year)
        children = spm_unit.sum(age < p.age_threshold.minor_child)
        support = spm_unit.sum(person("child_support_received", period))
        limit = min_(children * disregard.per_child, disregard.max)
        return max_(min_(support, limit), 0)

    def formula_2014_02(spm_unit, period, parameters):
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
        is_parent, is_caretaker, lives_with_spouse, _ = caretaker_flags(person, period)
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
        # A student within the child age limit keeps their own receipt
        # unless they are a parent or a designated caretaker.
        adult_payee = (
            (age >= ages.minor_child)
            & (reported > 0)
            & ((age >= age_limit) | is_parent | is_caretaker)
        )
        children = eligible_recipient & ~adult_payee
        direct = where(adult_payee, 0, reported)
        unpaid = children & (direct == 0)
        recipients = where(spm_unit.project(spm_unit.any(unpaid)), unpaid, children)
        pool = spm_unit.sum(where(adult_payee, reported, 0))
        count = spm_unit.sum(recipients)
        share = pool / max_(count, 1)
        inferred = where(
            spm_unit.project(count > 0),
            direct + where(recipients, spm_unit.project(share), 0),
            reported,
        )
        support = where(spm_unit.project(allocated), max_(allocation, 0), inferred)
        disregard = p.income.child_support_disregard
        capped = spm_unit.sum(
            where(eligible_recipient, min_(support, disregard.per_child), 0)
        )
        return min_(min_(capped, disregard.max), spm_unit.sum(reported))
