from policyengine_us.model_api import *


def va_age_deduction_total(p, fixed_count, income_based_count, agi, filing_status):
    """Total Virginia age deduction for the given numbers of claimants.

    Va. Code § 58.1-322.03(5) grants (a) a fixed amount to each claimant born
    on or before the birth-year limit, which is not income-tested, and (b) the
    same amount to each other claimant aged 65 or older, reduced by $1 for every
    $1 of adjusted federal AGI over the threshold. The reduction applies to the
    combined (b) amount of the claimants (Age 65 and Older Deduction Worksheet,
    lines 1 and 9-14).
    """
    excess = max_(agi - p.threshold[filing_status], 0)
    income_based = max_(p.amount * income_based_count - excess, 0)
    return p.amount * fixed_count + income_based


def va_age_deduction_choice(
    p,
    year,
    age_head,
    age_spouse,
    head_disability,
    spouse_disability,
    agi,
    filing_status,
    claims_credit,
):
    """Whether the head and the spouse claim the Virginia age deduction.

    A person who claims the age deduction may not also claim the disability
    income subtraction (Va. Code § 58.1-322.02(4)); each eligible spouse takes
    the one "that gives you the greatest tax benefit" (2026 Form 760
    instructions, Line 4). Among the head and spouse aged 65 or older, this
    picks the combination of claimants with the largest age deduction plus
    disability subtraction of those not claiming the age deduction, keeping
    fewer claimants on a tie. No one claims the age deduction when the tax unit
    claims the low-income credit or the Virginia EITC instead
    (Va. Code § 58.1-339.8(D)(5)).

    Returns head_claims, spouse_claims, head_fixed, spouse_fixed, where
    *_fixed marks a person born before the birth-year limit.
    """
    head_eligible = age_head >= p.age_minimum
    spouse_eligible = age_spouse >= p.age_minimum
    head_fixed = (year - age_head) < p.birth_year_limit_for_full_amount
    spouse_fixed = (year - age_spouse) < p.birth_year_limit_for_full_amount
    # Neither claims: both keep their disability subtractions.
    best_value = head_disability + spouse_disability
    head_claims = np.zeros_like(head_eligible, dtype=bool)
    spouse_claims = np.zeros_like(head_eligible, dtype=bool)
    for head_choice, spouse_choice in [(1, 0), (0, 1), (1, 1)]:
        valid = ((head_choice == 0) | head_eligible) & (
            (spouse_choice == 0) | spouse_eligible
        )
        # head_choice and spouse_choice are Python ints, so these are counts.
        fixed_count = head_choice * head_fixed + spouse_choice * spouse_fixed
        income_based_count = head_choice * ~head_fixed + spouse_choice * ~spouse_fixed
        value = (
            va_age_deduction_total(
                p, fixed_count, income_based_count, agi, filing_status
            )
            + (1 - head_choice) * head_disability
            + (1 - spouse_choice) * spouse_disability
        )
        better = valid & (value > best_value)
        best_value = where(better, value, best_value)
        head_claims = where(better, head_choice == 1, head_claims)
        spouse_claims = where(better, spouse_choice == 1, spouse_claims)
    return (
        head_claims & ~claims_credit,
        spouse_claims & ~claims_credit,
        head_fixed,
        spouse_fixed,
    )
