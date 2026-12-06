import numpy as np


def separate_filers(tax_unit, period):
    """Return the MFS mask and each filer's spouse return index, or their own."""
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    person = tax_unit.members
    marital_unit = person.marital_unit
    separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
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


def separate_filer_income_limits(tax_unit, period, parameters, spouse):
    """Return own modified income, its limit, and whether combined income qualifies."""
    p = parameters(period).gov.states.ia.tax.income.tax_exempt
    age = tax_unit("greater_age_head_spouse", period)
    senior = np.maximum(age, age[spouse]) >= p.elderly_age
    limits = p.income_limit
    individual_limit = np.where(senior, limits.single_elderly, limits.single_nonelderly)
    combined_limit = np.where(senior, limits.other_elderly, limits.other_nonelderly)
    income = tax_unit("ia_modified_income", period)
    spouse_income = np.where(
        spouse != np.arange(tax_unit.count),
        income[spouse],
        tax_unit("ia_nonfiling_spouse_modified_income", period),
    )
    return income, individual_limit, income + spouse_income <= combined_limit
