import numpy as np

# Stands for a spouse's income that nobody reported. The web API publishes
# defaults as JSON, which has no infinity. Single precision stores it exactly.
UNREPORTED_INCOME = 1_000_000_000


def _separate_heads(tax_unit, period):
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    head = tax_unit.members("is_tax_unit_head", period)
    return separate, head & tax_unit.project(separate)


def separate_filers(tax_unit, period):
    """Return the MFS mask and each filer's spouse return index, or their own."""
    separate, separate_head = _separate_heads(tax_unit, period)
    marital_unit = tax_unit.members.marital_unit
    person_return = tax_unit.members_entity_id

    # Pair heads of two distinct returns in the same two-person marital unit.
    paired_head = (
        separate_head
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(separate_head) == 2)
        & (marital_unit.min(person_return) != marital_unit.max(person_return))
    )
    spouse_return = marital_unit.sum(person_return) - person_return
    spouse_plus_one = tax_unit.sum(np.where(paired_head, spouse_return + 1, 0))
    own_return = np.arange(tax_unit.count)
    spouse = np.where(spouse_plus_one > 0, spouse_plus_one - 1, own_return)
    return separate, spouse.astype(np.intp)


def older_spouse_age(tax_unit, period, spouse):
    """Return the older spouse's age, counting a separate filer's spouse.

    Iowa Code 422.5(3)(c) reads the age of either spouse, so a spouse in the
    marital unit counts even without a separate return of their own.
    """
    age = tax_unit("greater_age_head_spouse", period)
    _, separate_head = _separate_heads(tax_unit, period)
    person = tax_unit.members
    couple_age = person.marital_unit.max(person("age", period))
    marital_age = tax_unit.max(np.where(separate_head, couple_age, 0))
    return np.maximum(np.maximum(age, age[spouse]), marital_age)


def separate_filer_carries_loss(tax_unit, period):
    """Return whether either spouse of a separate filer elects to carry a loss."""
    separate, separate_head = _separate_heads(tax_unit, period)
    person = tax_unit.members
    elects = tax_unit("ia_elects_to_carry_net_operating_loss", period)
    filer_elects = tax_unit.project(elects) & person(
        "is_tax_unit_head_or_spouse", period
    )
    couple_elects = person.marital_unit.sum(filer_elects) > 0
    return separate & (elects | tax_unit.any(separate_head & couple_elects))


def separate_filer_spouse_income(tax_unit, period, spouse):
    """Return additional spouse income, infinite when unreported.

    A spouse in this tax unit already contributes to its modified income.
    Adding zero leaves the unit with the full share of alternate tax.
    """
    reported = tax_unit("ia_nonfiling_spouse_modified_income", period)
    reported = np.where(reported >= UNREPORTED_INCOME, np.inf, reported)
    return np.where(
        spouse != np.arange(tax_unit.count),
        tax_unit("ia_modified_income", period)[spouse],
        np.where(tax_unit("tax_unit_married", period), 0, reported),
    )


def separate_filer_income_limits(tax_unit, period, parameters, spouse):
    """Return own modified income, its limit, and whether the couple qualifies.

    The couple qualifies when combined income is within the limit and neither
    spouse elects to carry a net operating loss.
    """
    p = parameters(period).gov.states.ia.tax.income.tax_exempt
    senior = older_spouse_age(tax_unit, period, spouse) >= p.elderly_age
    limits = p.income_limit
    individual_limit = np.where(senior, limits.single_elderly, limits.single_nonelderly)
    combined_limit = np.where(senior, limits.other_elderly, limits.other_nonelderly)
    income = tax_unit("ia_modified_income", period)
    spouse_income = separate_filer_spouse_income(tax_unit, period, spouse)
    couple_qualifies = (
        income + spouse_income <= combined_limit
    ) & ~separate_filer_carries_loss(tax_unit, period)
    # Iowa Code 422.5(2)-(3): test the whole unit against the couple's limit, but
    # only if the spouse has no linked return. Another adult in the unit, such as
    # a grown child, isn't the spouse then.
    spouse_in_unit = tax_unit("tax_unit_married", period) & (
        spouse == np.arange(tax_unit.count)
    )
    unit_limit = np.where(spouse_in_unit, combined_limit, individual_limit)
    return income, unit_limit, couple_qualifies
