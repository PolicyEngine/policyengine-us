from policyengine_us.model_api import *


def limited_deductions(person, period, parameters, total, *, separate):
    """2017 Montana Form 2, Worksheet VI-IDL, lines 1 through 10."""
    # Earlier worksheets had different thresholds. Do not backfill 2017.
    if period.start.year < 2017:
        return total
    p = parameters(period).gov.states.mt.tax.income.deductions.itemized.limitation
    if not p.rate:
        return total

    if separate:
        # Medical costs are exempt and added after the allocation decision.
        excluded = add(person, period, p.excluded_indiv)
        agi = person("mt_agi_indiv", period)
        threshold = p.threshold.SEPARATE
    else:
        unit = person.tax_unit
        # Only the filers' investment interest entered the joint total.
        interest = person("investment_interest_expense", period)
        filers = person("is_tax_unit_head_or_spouse", period)
        excluded = add(unit, period, p.excluded_joint) + unit.sum(filers * interest)
        agi = unit("mt_agi_joint", period)
        threshold = p.threshold[unit("filing_status", period)]

    cap = p.cap * max_(0, total - excluded)
    reduction = p.rate * max_(0, agi - threshold)
    return total - min_(cap, reduction)
