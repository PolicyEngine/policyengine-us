from policyengine_us.model_api import *


CENT = 0.01


def entered_amount(amount):
    """The amount in double precision, to the cent if it stands for a whole cent."""
    stored = amount.astype(np.float64)
    nearest = np.round(stored, 2)
    half_step = np.spacing(np.abs(amount)).astype(np.float64) / 2
    return where(np.abs(stored - nearest) <= half_step, nearest, stored)


def whole_cents_stored_as(amount):
    """The lowest and the highest whole cent that is stored as this amount.

    Above $131,072 the model stores fewer than a hundred amounts to the dollar, so
    one stored amount can stand for several entries.
    """
    nearest = np.round(amount.astype(np.float64) / CENT)
    half_step = np.spacing(np.abs(amount)).astype(np.float64) / 2 / CENT
    cents = amount.astype(np.float64) / CENT
    lowest = np.minimum(np.ceil(cents - half_step), nearest)
    highest = np.maximum(np.floor(cents + half_step), nearest)
    return lowest, highest


class nd_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for North Dakota TANF due to resources"
    definition_period = MONTH
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=19"
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.resources.limit
        # SSI recipients and their own assets stay out of the household
        # (N.D.A.C. 75-02-01.2-37 and -40), and so do a left-out child and an adult
        # outside the household. The
        # model doesn't know who owns the real estate, or assets entered only for
        # the unit, so those still count. A stepparent's assets count too
        # (400-19-55-05-20).
        person = spm_unit.members
        outside = (
            person("nd_tanf_receives_ssi", period)
            | person("nd_tanf_is_left_out_child", period)
            | person("nd_tanf_is_outside_household", period)
        )
        # Take each kind of a member's assets as entered, and add them up in double
        # precision. Beside $300,000 of somebody who is left out, the unit's total can
        # lose the cent that decides.
        year = period.this_year
        bank_accounts = person("bank_account_assets", year)
        stocks = person("stock_assets", year)
        bonds = person("bond_assets", year)
        own_assets = (
            entered_amount(bank_accounts)
            + entered_amount(stocks)
            + entered_amount(bonds)
        )
        total = spm_unit("spm_unit_cash_assets", year)
        cash_assets = spm_unit.sum(where(outside, 0, own_assets))
        # Without an entry for any unit the total only adds up the members' assets.
        if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", year):
            lowest_total, _ = whole_cents_stored_as(total)
            highest_own = spm_unit.sum(
                whole_cents_stored_as(bank_accounts)[1]
                + whole_cents_stored_as(stocks)[1]
                + whole_cents_stored_as(bonds)[1]
            )
            # By its definition the total is the sum of the members' assets. If less is
            # entered, or as much as the stored amounts allow, their own amounts decide.
            unit_only = entered_amount(total) - spm_unit.sum(own_assets)
            cash_assets += where(lowest_total > highest_own, unit_only, 0)
        real_estate_equity = spm_unit("nd_tanf_countable_real_estate_equity", period)
        # Compare in cents to remove floating-point error at the inclusive limit.
        resources = np.round(cash_assets + real_estate_equity, 2)
        # The table starts at one person. A unit with nobody left gets no grant.
        unit_size = max_(
            spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(outside), 1
        )
        capped_size = min_(unit_size, 2).astype(int)
        base_limit = p.base[capped_size]
        additional = max_(unit_size - 2, 0) * p.increment
        return resources <= base_limit + additional
