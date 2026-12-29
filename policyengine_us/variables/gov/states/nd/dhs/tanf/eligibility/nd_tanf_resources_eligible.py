from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_countable_real_estate_equity import (
    countable_equity,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_family_resources_eligible import (
    within_limit,
)


CENTS = 100


def is_stored_as(cents, amount):
    """Whether the model stores this number of cents as this amount."""
    return (cents / CENTS).astype(amount.dtype) == amount


def entered_amount(amount):
    """The amount in double precision, to the cent if it stands for a whole cent."""
    stored = amount.astype(np.float64)
    nearest = np.round(stored * CENTS)
    return where(is_stored_as(nearest, amount), nearest / CENTS, stored)


def whole_cents_stored_as(amount):
    """The lowest and the highest whole cent that is stored as this amount.

    Above $131,072 the model stores fewer than a hundred amounts to the dollar, so
    one stored amount can stand for several entries. They reach halfway to the stored
    number before it and halfway to the one after it. At a power of two, such as
    $262,144, the step before is half as wide as the step after.
    """
    stored = amount.astype(np.float64)
    nearest = np.round(stored * CENTS)
    before = np.nextafter(amount, np.full_like(amount, -np.inf)).astype(np.float64)
    after = np.nextafter(amount, np.full_like(amount, np.inf)).astype(np.float64)
    lowest = np.ceil((before + stored) / 2 * CENTS)
    highest = np.floor((stored + after) / 2 * CENTS)
    # A cent that lies exactly halfway belongs to only one of the two numbers.
    lowest = where(is_stored_as(lowest, amount), lowest, lowest + 1)
    highest = where(is_stored_as(highest, amount), highest, highest - 1)
    return np.minimum(lowest, nearest), np.maximum(highest, nearest)


def family_assets(person, period):
    # SSI recipients and their own assets stay out of the household
    # (N.D.A.C. 75-02-01.2-37 and -40), and so do a left-out child and an adult
    # outside the household. The
    # model doesn't know who owns the real estate, or assets entered only for
    # the unit, so those still count. A stepparent's assets count too
    # (400-19-55-05-20).
    outside = (
        person("nd_tanf_receives_ssi", period)
        | person("nd_tanf_is_left_out_child", period)
        | person("nd_tanf_is_outside_household", period)
    )
    own_assets, unassigned = yearly_assets(person, period.this_year)
    return outside, where(outside, 0, own_assets), unassigned


def yearly_assets(person, year):
    """Members' accounts and cash reported only for the unit."""
    spm_unit = person.spm_unit
    # Take each kind of a member's assets as entered, and add them up in double
    # precision. Beside $300,000 of somebody who is left out, the unit's total can
    # lose the cent that decides.
    bank_accounts = person("bank_account_assets", year)
    stocks = person("stock_assets", year)
    bonds = person("bond_assets", year)
    own_assets = (
        entered_amount(bank_accounts) + entered_amount(stocks) + entered_amount(bonds)
    )
    total = spm_unit("spm_unit_cash_assets", year)
    unassigned = person.filled_array(0)
    # Without an entry for any unit the total only adds up the members' assets.
    if has_input_for_period(person.simulation, "spm_unit_cash_assets", year):
        lowest_total, _ = whole_cents_stored_as(total)
        highest_own = spm_unit.sum(
            whole_cents_stored_as(bank_accounts)[1]
            + whole_cents_stored_as(stocks)[1]
            + whole_cents_stored_as(bonds)[1]
        )
        # By its definition the total is the sum of the members' assets. If less is
        # entered, or as much as the stored amounts allow, their own amounts decide.
        unit_only = entered_amount(total) - spm_unit.sum(own_assets)
        unassigned = where(lowest_total > highest_own, unit_only, 0)
    return own_assets, unassigned


class nd_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for North Dakota TANF due to resources"
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=19"
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.resources.limit
        person = spm_unit.members
        outside, own_assets, unassigned = family_assets(person, period)
        cash_assets = spm_unit.sum(own_assets) + spm_unit.max(unassigned)
        real_estate_equity = countable_equity(spm_unit, period)
        # The table starts at one person. A unit with nobody left gets no grant.
        unit_size = max_(
            spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(outside), 1
        )
        combined = within_limit(cash_assets, real_estate_equity, unit_size, p)
        head = person("nd_tanf_is_separate_family_head", period.this_year)
        split = spm_unit.sum(head) > 1
        if not np.any(split):
            return combined
        passes = person.tax_unit("nd_tanf_family_resources_eligible", period)
        return where(split, spm_unit.any(head & passes), combined)
