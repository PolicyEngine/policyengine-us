from policyengine_us.model_api import *


def owner_share_of_tax_unit_amount(
    person, period, tax_unit_variable, person_variable, business_earnings
):
    """Each spouse's part of a deduction that only a business owner has.

    Own amounts go first, as in `person_share_of_tax_unit_amount`. Without
    them the whole amount belongs to the head or spouse with business
    earnings, if the entries show one possible owner. With two owners, or
    none, the entries can't tell, and each spouse takes half.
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
    earns = person(business_earnings, period) > 0
    # Partnership or S corporation income without earnings from the
    # business leaves open whether this spouse is an owner with a plan.
    may_own = earns | (person("partnership_s_corp_income", period) != 0)
    one_owner = tax_unit.sum(filer & may_own) == 1
    owner = filer & earns & one_owner
    settled = tax_unit.any(owner) & ~has_own
    amount = tax_unit(tax_unit_variable, period)
    return where(filer & settled, owner * amount, share)
