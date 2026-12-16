from policyengine_us.model_api import max_, min_, where
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income.earned.mn_mfip_countable_earned_income import (
    countable_earnings_by_member,
)


def _prorate(spm_unit, unit_amount, member_weights):
    total = spm_unit.project(spm_unit.sum(member_weights))
    return spm_unit.project(unit_amount) * member_weights / where(total > 0, total, 1)


def deduct_child_support_paid(
    spm_unit, period, parameters, countable_earned, countable_unearned
):
    person = spm_unit.members
    support_paid = person("mn_mfip_child_support_paid", period)

    # Eligibility includes a unit-level dependent care deduction.
    net_earnings = countable_earnings_by_member(person, period, parameters)
    earned_by_member = _prorate(spm_unit, max_(countable_earned, 0), net_earnings)

    gross_unearned = person("mn_mfip_gross_unearned_income", period)
    rsdi_exclusion = person("mn_mfip_rsdi_income_exclusion", period)
    support_received = max_(person("child_support_received", period), 0)
    support_exclusion = _prorate(
        spm_unit,
        spm_unit("mn_mfip_child_support_income_exclusion", period),
        support_received,
    )
    # Child support reported by a caregiver remains in unit income, but
    # belongs to the child and cannot offset the caregiver's payments.
    support_owned_by_payer = where(
        person("is_child", period.this_year), support_received - support_exclusion, 0
    )
    unearned_by_member = max_(
        gross_unearned - rsdi_exclusion - support_received + support_owned_by_payer, 0
    )

    # Apply the deduction to the payer's own earned income first.
    from_earned = min_(support_paid, earned_by_member)
    from_unearned = min_(support_paid - from_earned, unearned_by_member)
    return (
        countable_earned - min_(spm_unit.sum(from_earned), max_(countable_earned, 0)),
        countable_unearned
        - min_(spm_unit.sum(from_unearned), max_(countable_unearned, 0)),
    )
