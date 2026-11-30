from policyengine_us.model_api import max_, min_, where


def _prorate(spm_unit, unit_amount, member_weights):
    total = spm_unit.project(spm_unit.sum(member_weights))
    return spm_unit.project(unit_amount) * member_weights / where(total > 0, total, 1)


def deduct_child_support_paid(
    spm_unit, period, parameters, countable_earned, countable_unearned
):
    p = parameters(period).gov.states.mn.dcyf.mfip.income
    person = spm_unit.members
    support_paid = (
        max_(person("child_support_expense", period), 0)
        * p.deductions.child_support_paid
    )

    # Allocate the unit's net earnings by each member's earnings above
    # the flat disregard. Eligibility also accounts for dependent care.
    earnings = person("tanf_gross_earned_income", period)
    earnings_above_flat = max_(earnings - p.earned_income_disregard.flat_amount, 0)
    earned_by_member = _prorate(
        spm_unit, max_(countable_earned, 0), earnings_above_flat
    )

    gross_unearned = person("mn_mfip_gross_unearned_income", period)
    rsdi_exclusion = person("mn_mfip_rsdi_income_exclusion", period)
    support_received = max_(person("child_support_received", period), 0)
    support_exclusion = _prorate(
        spm_unit,
        spm_unit("mn_mfip_child_support_income_exclusion", period),
        support_received,
    )
    unearned_by_member = max_(gross_unearned - rsdi_exclusion - support_exclusion, 0)

    # Apply the deduction to the payer's own earned income first.
    from_earned = min_(support_paid, earned_by_member)
    from_unearned = min_(support_paid - from_earned, unearned_by_member)
    return (
        countable_earned - min_(spm_unit.sum(from_earned), max_(countable_earned, 0)),
        countable_unearned
        - min_(spm_unit.sum(from_unearned), max_(countable_unearned, 0)),
    )
