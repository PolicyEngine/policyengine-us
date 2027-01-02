from policyengine_us.model_api import *


def owner_share_of_tax_unit_amount(
    person,
    period,
    tax_unit_variable,
    person_variable,
    business_earnings,
    plan_business,
    unnamed,
    payments,
):
    """Each spouse's part of a deduction that only a business owner has.

    Own amounts go first, as in `person_share_of_tax_unit_amount`. Without
    them the whole amount belongs to the head or spouse whose business
    earnings cover it, if the entries show one possible owner. Otherwise the
    entries can't tell, and each spouse takes half.
    """
    share = person_share_of_tax_unit_amount(
        person,
        period,
        tax_unit_variable,
        person_variable,
        split_between_spouses=True,
    )
    tax_unit = person.tax_unit
    own = person(person_variable, period)
    has_own = tax_unit.sum(own * on_federal_return(person, period)) > 0
    filer = person("is_tax_unit_head_or_spouse", period)
    earnings = person(business_earnings, period)
    # A spouse who names the plan's business may own it even when the
    # earnings entries show only wages, as for an S corporation shareholder.
    business = person(plan_business, period)
    may_own = (earnings > 0) | (business != business.possible_values[unnamed])
    # So may one who reports payments or has a profit beside a larger loss.
    for name in (*payments, "self_employment_income", "sstb_self_employment_income"):
        may_own = may_own | (person(name, period) > 0)
    for name in ("partnership_s_corp_income", "partnership_income", "s_corp_income"):
        may_own = may_own | (person(name, period) != 0)
    amount = tax_unit(tax_unit_variable, period)
    # The deduction can't exceed the owner's earnings. Returns use whole dollars.
    covered = amount <= earnings + 1
    owner = filer & may_own & covered & (tax_unit.sum(filer & may_own) == 1)
    # Without entered roles the model can take an unmarried partner for a spouse.
    married = person.marital_unit.sum(filer) > 1
    settled = tax_unit.any(owner) & ~has_own & married
    return where(filer & settled, owner * amount, share)
