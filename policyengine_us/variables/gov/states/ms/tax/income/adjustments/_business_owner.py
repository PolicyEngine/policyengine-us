from policyengine_us.model_api import *


def owner_share_of_tax_unit_amount(
    person,
    period,
    tax_unit_variable,
    person_variable,
    business_earnings,
    plan_business,
):
    """Each spouse's part of a deduction that only a business owner has.

    Own amounts go first, as in `person_share_of_tax_unit_amount`. Without
    them the whole amount belongs to the head or spouse with business
    earnings, if the entries show one possible owner. A deduction above
    those earnings can't be that owner's alone (26 U.S.C. 162(l)(2)(A) and
    404(a)(8)(C)). Then, and with two owners or none, the entries can't tell,
    and each spouse takes half.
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
    earns = earnings > 0
    # Partnership or S corporation income without earnings from the
    # business, a profit that another business's loss offsets, or a named
    # plan leaves open whether this spouse is an owner with a plan.
    plan = person(plan_business, period).decode_to_str()
    may_own = (
        earns
        | (person("partnership_s_corp_income", period) != 0)
        | (person("self_employment_income", period) > 0)
        | (person("sstb_self_employment_income", period) > 0)
        | ~np.isin(plan, ["ALL", "UNSPECIFIED"])
    )
    one_owner = tax_unit.sum(filer & may_own) == 1
    amount = tax_unit(tax_unit_variable, period)
    # The return may enter the deduction in whole dollars.
    owner = filer & earns & one_owner & (amount <= np.ceil(earnings))
    settled = tax_unit.any(owner) & ~has_own
    return where(filer & settled, owner * amount, share)
