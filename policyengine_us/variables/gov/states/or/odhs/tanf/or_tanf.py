from importlib import import_module

from policyengine_us.model_api import *

# The Oregon package name is a Python keyword.
caretaker_flags = import_module(
    "policyengine_us.variables.gov.states.or.odhs.tanf._caretakers"
).caretaker_flags


def only_adult(spm_unit, period, parameters):
    """Whether the unit has one adult, not counting a pupil of 18."""
    person = spm_unit.members
    year = period.this_year
    ages = parameters(period).gov.states["or"].odhs.tanf.age_threshold
    age = person("age_in_month", period)
    pupil = (
        (age < ages.secondary_student)
        & person("is_full_time_student", year)
        & person("is_in_secondary_school", year)
    )
    return spm_unit.sum((age >= ages.minor_child) & ~pupil) == 1


class or_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0080.pdf#page=2",
        "https://www.oregonlegislature.gov/bills_laws/ors/ors412.html#412.024",
        "https://oregon.public.law/rules/oar_461-155-0030",
        "https://oregon.public.law/rules/oar_461-165-0060",
    )
    defined_for = "or_tanf_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        payment_standard = spm_unit("or_tanf_payment_standard", period)
        adjusted_income = spm_unit("or_tanf_adjusted_income", period)
        # The archived rules begin in January 2014.
        if period.start >= (2014, 2, 1):
            # OAR 461-145-0080(4)(c)-(d), until June 2022 (5)(a)-(b), and
            # ORS 412.024(1): assume assignment to the state. With one
            # caretaker, support affects eligibility but does not reduce
            # the initial or ongoing grant.
            person = spm_unit.members
            _, _, _, caretakers = caretaker_flags(person, period)
            support = spm_unit.sum(max_(person("child_support_received", period), 0))
            disregard = spm_unit("or_tanf_child_support_disregard", period)
            countable = spm_unit("or_tanf_countable_income", period)
            earned = add(spm_unit, period, ["tanf_gross_earned_income"])
            counted_support = min_(
                max_(support - disregard, 0), max_(countable - earned, 0)
            )
            count = spm_unit.sum(caretakers)
            # Without entries on parents, the only adult is the caretaker.
            one_caretaker = (count == 1) | (
                (count == 0) & only_adult(spm_unit, period, parameters)
            )
            adjusted_income = adjusted_income - where(one_caretaker, counted_support, 0)
        calculated_benefit = max_(payment_standard - adjusted_income, 0)
        capped_benefit = min_(calculated_benefit, payment_standard)
        return where(
            capped_benefit >= p.minimum_benefit,
            capped_benefit,
            0,
        )
