from policyengine_us.model_api import max_, min_, where


def deduct_child_support_paid(
    spm_unit, period, parameters, countable_earned, countable_unearned
):
    """Take court-ordered child support paid off the payer's own income.

    Minn. Stat. 142G.16, subds. 1(b)(3) and 2(b), limits the deduction to "the
    income of the person with the legal obligation to pay support". It comes off
    earned income first, then unearned income.
    """
    person = spm_unit.members
    p = parameters(period).gov.states.mn.dcyf.mfip.income.earned_income_disregard
    after_flat = person("mn_mfip_earned_income_after_flat_disregard", period)
    # Child support that somebody receives belongs to the child.
    own_unearned = (
        person("mn_mfip_gross_unearned_income", period)
        - person("child_support_received", period)
        - person("mn_mfip_rsdi_income_exclusion", period)
    )
    return deduct_from_payers(
        spm_unit,
        person("mn_mfip_child_support_expense", period),
        max_(after_flat, 0) * (1 - p.rate),
        own_unearned,
        countable_earned,
        countable_unearned,
    )


def deduct_from_payers(
    spm_unit, paid, own_earned, own_unearned, countable_earned, countable_unearned
):
    """The deduction for given amounts, all monthly or all yearly."""
    paid = max_(paid, 0)
    # The unit's amount can be lower than the payer's because of dependent care
    # or another member's loss.
    own_earned = min_(own_earned, spm_unit.project(countable_earned))
    own_unearned = max_(own_unearned, 0)
    # Several payers can't take off more than the unit's earned income together.
    # Each one's rest then comes off their own unearned income.
    from_earned = min_(paid, own_earned)
    total = spm_unit.project(spm_unit.sum(from_earned))
    unit_earned = spm_unit.project(countable_earned)
    from_earned = from_earned * min_(1, unit_earned / where(total > 0, total, 1))
    from_unearned = min_(paid - from_earned, own_unearned)
    return (
        countable_earned - min_(spm_unit.sum(from_earned), countable_earned),
        countable_unearned
        - min_(spm_unit.sum(from_unearned), max_(countable_unearned, 0)),
    )
