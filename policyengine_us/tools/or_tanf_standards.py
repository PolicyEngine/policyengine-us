import numpy as np


def round_or_tanf_amount(amount):
    """Remove single-precision noise from a monthly dollar amount.

    Amounts are rounded to a tenth of a cent, not a cent, because the 50%
    earned income deduction can leave half a cent.
    """
    return np.round(np.asarray(amount, dtype=np.float64), 3)


def or_tanf_standard(size, household_size, has_adult, p):
    """Monthly amount from the adult or the child-only chart in OAR 461-155-0030.

    The child-only chart ends with a 9+ group row and a 10+ household column.
    Where that chart has no amount, the adult chart applies, as it did before
    the child-only chart was modeled.
    """
    max_size = p.maximum_need_group_size
    adult_amount = (
        p.payment_standard.amount[np.clip(size, 1, max_size)]
        + np.maximum(size - max_size, 0) * p.payment_standard.additional_person
    )
    row = np.clip(size, 1, max_size - 1)
    column = np.clip(household_size, 2, max_size)
    child_only_amount = np.where(
        household_size >= 2, p.payment_standard.child_only_amount[row][column], 0
    )
    amount = np.where(
        has_adult | (child_only_amount == 0), adult_amount, child_only_amount
    )
    return np.where(size > 0, amount, 0)


def or_tanf_support_child(person, period, parameters):
    """Use the same annual ages as the federal TANF demographic test."""
    year = period.this_year
    age = person("age", year)
    limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    return age < np.where(
        person("is_in_secondary_school", year), limits.student, limits.non_student
    )


def or_tanf_support_transfer(person, period, parameters):
    """Move adult collections only when the children's income treatment differs.

    Mixed cases already count everyone in both groups. Within a single
    treatment, leave receipts in place for the person-level disregard.
    """
    child = or_tanf_support_child(person, period, parameters)
    need = person("or_tanf_need_group_member", period)
    benefit = person("or_tanf_benefit_group_member", period)
    unit = person.spm_unit
    count = unit.sum(child)
    different = (need != unit.any(child & need)) | (
        benefit != unit.any(child & benefit)
    )
    move = ~child & (count > 0) & different
    collected = person("child_support_received", period) * move
    return child * unit.sum(collected) / np.maximum(count, 1) - collected
