from policyengine_us.model_api import *


CENT = 0.01


def to_the_cent(amount):
    return np.round(amount.astype(np.float64), 2)


def lost_in_storage(amount):
    """How far an entered amount can be from its stored one, beyond the cent."""
    step = np.spacing(np.abs(amount)).astype(np.float64)
    return where(step < CENT, 0, step / 2)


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
        # Take each kind of a member's assets to the cent, then add them up in double
        # precision. Beside $300,000 of somebody who is left out, the unit's total can
        # lose the cent that decides.
        year = period.this_year
        bank_accounts = person("bank_account_assets", year)
        stocks = person("stock_assets", year)
        bonds = person("bond_assets", year)
        own_assets = (
            to_the_cent(bank_accounts) + to_the_cent(stocks) + to_the_cent(bonds)
        )
        total = spm_unit("spm_unit_cash_assets", year)
        cash_assets = spm_unit.sum(where(outside, 0, own_assets))
        # Without an entry the total only adds up the members' assets.
        if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", year):
            unit_only = to_the_cent(total) - spm_unit.sum(own_assets)
            lost = lost_in_storage(bank_accounts) + lost_in_storage(stocks)
            lost = spm_unit.sum(lost + lost_in_storage(bonds))
            storage_error = lost + lost_in_storage(total) + CENT / 2
            unit_only = where(np.abs(unit_only) <= storage_error, 0, unit_only)
            # A total below the members' own assets contradicts them. Then it decides,
            # and only the assets of SSI recipients come off it. Everybody else's are
            # in it, so everybody else counts for the limit too.
            receives_ssi = person("nd_tanf_receives_ssi", period)
            ssi_assets = where(receives_ssi, own_assets, 0)
            cash_assets = where(
                unit_only < 0,
                to_the_cent(total) - spm_unit.sum(ssi_assets),
                cash_assets + unit_only,
            )
            outside = where(spm_unit.project(unit_only < 0), receives_ssi, outside)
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
