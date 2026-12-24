from policyengine_us.model_api import *


def joint_return_amount(tax_unit, period, amount):
    """Add the two amounts of spouses who file separate returns.

    `amount` holds one value per tax unit. Every other tax unit keeps its own.
    Each spouse filing separately heads their own tax unit. Reach the other
    spouse's unit through the marital unit, only when it holds exactly two
    people who both head a separate-filing unit. When a situation omits marital
    units, `infer_missing_marital_units` can pair the only two separate filers
    in a household, unless something entered says they aren't a couple.
    """
    person = tax_unit.members
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
    couple = (person.marital_unit.nb_persons() == 2) & (
        person.marital_unit.sum(separate_head) == 2
    )
    # Only the head of a separate-filing unit can be in such a couple, so
    # each tax unit sums at most one couple member's combined amount.
    combined = person.marital_unit.sum(tax_unit.project(amount))
    return where(tax_unit.any(couple), tax_unit.sum(couple * combined), amount)
