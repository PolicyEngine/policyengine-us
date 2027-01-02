import numpy as np


def cents(amount):
    """Convert the stored dollar amount before doing any cent arithmetic."""
    return np.rint(np.asarray(amount, dtype=np.float64) * 100).astype(np.int64)


def contributor(
    tax_unit, role, amounts, counts, shared, gifts, limit, sole_filer_total=0
):
    """Return total, deduction, beneficiary count, listed gifts and excess.

    A filer without a count of their own takes `shared`, the count that
    another member of the return entered.
    """
    reported = tax_unit.sum(np.where(role, amounts, 0)).astype(np.int64)
    own_count = tax_unit.sum(np.where(role, counts, 0)).astype(np.int64)
    count = np.where(own_count > 0, own_count, shared)

    # A gift is recorded on its beneficiary. It can also appear in the
    # contributor's total, so never add the two representations together.
    gifts = np.where(tax_unit.project(tax_unit.any(role)), gifts, 0)
    itemized = tax_unit.sum(gifts).astype(np.int64)
    recipients = tax_unit.sum(gifts > 0).astype(np.int64)
    total = np.where(reported > 0, reported, itemized)
    capped = tax_unit.sum(np.minimum(gifts, tax_unit.project(limit))).astype(np.int64)

    # Estimate the balance for beneficiaries without itemized gifts.
    # If the split cannot explain the total, use the total and count alone.
    unlisted = np.maximum(count - recipients, 0)
    # Each entry covers all accounts for its beneficiary, so any balance
    # must cover at least one other beneficiary.
    unlisted = np.where((count == 0) & (recipients > 0), 1, unlisted)
    use_balance = (reported == 0) & (recipients > 0) & (unlisted > 0)
    total = np.where(use_balance, np.maximum(total, sole_filer_total), total)
    remainder = total - itemized
    use_gifts = (remainder == 0) | ((remainder > 0) & (unlisted > 0))
    deduction = np.where(
        use_gifts,
        capped + np.minimum(remainder, unlisted * limit),
        np.minimum(total, np.maximum(count, 1) * limit),
    )
    listed = np.where(use_gifts, np.maximum(own_count, recipients), own_count)
    return total, deduction, listed, itemized, itemized - capped


def matches_breakdown(tax_unit, total, eligible, amounts, filers, others, inclusive):
    """Match exact cents first, allowing for lost precision on large totals."""
    # Above the point where adjacent float32 values span more than a cent,
    # the stored total and its independently stored parts can differ. Keep
    # the previous allowance of 1.5 steps only where cents are unresolvable.
    step = np.spacing(total.astype(np.float32)).astype(np.float64) * 100
    tolerance = np.where(step > 1, np.floor(1.5 * step), 0).astype(np.int64)
    entered = cents(total)

    # Whole-dollar inclusive totals can reflect rounding before or after
    # summation. Keep the filers' cents when those entries explain the total.
    all_members = tax_unit.sum(amounts).astype(np.int64)
    rounded_parts = tax_unit.sum((amounts + 50) // 100).astype(np.int64) * 100
    rounded_sum = ((all_members + 50) // 100) * 100
    rounded_match = (
        inclusive
        & (others > 0)
        & (filers > 0)
        & ((entered == rounded_parts) | (entered == rounded_sum))
    )

    # A zero can be a stored default when a different return supplies a
    # total. The usual computed total includes every member's contribution.
    return (
        (entered == 0)
        | (np.abs(entered - all_members) <= tolerance)
        | (np.abs(eligible - filers) <= tolerance)
        | (np.abs(entered - filers - others) <= tolerance)
        | rounded_match
    )
