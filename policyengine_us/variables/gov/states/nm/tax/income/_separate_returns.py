from policyengine_us.model_api import *


def joint_return_amount(tax_unit, period, amount, couple=None):
    """Add the two amounts of spouses who file separate returns.

    `amount` holds one value per tax unit. Every other tax unit keeps its own.
    `couple` marks the filers of those returns, one on each. Without it, they
    are two people who each head a separate-filing unit and share a marital
    unit with nobody else. When a situation omits marital units,
    `infer_missing_marital_units` can pair the only two separate filers in a
    household, unless something entered says they aren't a couple.
    """
    person = tax_unit.members
    if couple is None:
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
        couple = (person.marital_unit.nb_persons() == 2) & (
            person.marital_unit.sum(separate_head) == 2
        )
    # Only the filer of a separate return can be in such a couple, so
    # each tax unit sums at most one couple member's combined amount.
    combined = person.marital_unit.sum(tax_unit.project(amount))
    return where(tax_unit.any(couple), tax_unit.sum(couple * combined), amount)
