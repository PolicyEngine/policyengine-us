from policyengine_us.model_api import *


def nj_category_loss_offset(person, period, income, loss):
    """The part of a person's income in a category that same-category losses
    offset on their New Jersey return.

    N.J.S.A. 54A:5-2 lets losses within one category of gross income offset
    other income in that category during the year, but never income in
    another category, and a category left negative is reported as zero. A
    person's losses first offset their own income in the category. On a
    joint return the category's line combines both spouses, so a spouse's
    remaining losses offset the other spouse's remaining income in it,
    shared in proportion to that income. Dependents' amounts belong on their
    own returns, and spouses filing separately do not pool.
    """
    income = max_(income, 0)
    loss = max_(loss, 0)
    own_offset = min_(loss, income)
    filing_status = person.tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    pooled = joint & person("is_tax_unit_head_or_spouse", period)
    # The tax unit sums below are repeated for each member.
    excess_loss = person.tax_unit.sum((loss - own_offset) * pooled)
    remaining_income = (income - own_offset) * pooled
    return_remaining_income = person.tax_unit.sum(remaining_income)
    excess_offset = min_(excess_loss, return_remaining_income)
    share = np.divide(
        remaining_income,
        return_remaining_income,
        out=np.zeros_like(remaining_income),
        where=return_remaining_income > 0,
    )
    return own_offset + share * excess_offset


def nj_category_line_share(person, period, net):
    """A person's share of a category line of gross income on their New
    Jersey return, given the person's net income in the category (negative
    for a net loss).

    The return reports each category netted, with a net loss as zero
    (N.J.S.A. 54A:5-2). Schedules NJ-BUS-1 and NJ-DOP list every business,
    partnership, S corporation, property or transaction on the return and
    add the amounts "netting profits with losses" (or income or gains with
    losses) before entering the total on NJ-1040 lines 18, 19, 21, 22 and
    23. On a joint return, the category line therefore nets both spouses and
    is floored once: a spouse's net loss offsets the other spouse's net
    income in the category, shared in proportion to that income. Dependents'
    amounts belong on their own returns, and spouses filing separately do
    not pool, so for them this is the person's own net income floored at
    zero.
    """
    income = max_(net, 0)
    loss = max_(-net, 0)
    return income - nj_category_loss_offset(person, period, income, loss)
