from policyengine_us.model_api import *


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
        own_assets = add(
            person,
            period.this_year,
            ["bank_account_assets", "stock_assets", "bond_assets"],
        )
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year) - (
            spm_unit.sum(where(outside, own_assets, 0))
        )
        real_estate_equity = spm_unit("nd_tanf_countable_real_estate_equity", period)
        # Compare in cents to remove floating-point error at the inclusive limit.
        resources = np.round(cash_assets.astype(np.float64) + real_estate_equity, 2)
        # The table starts at one person. A unit with nobody left gets no grant.
        unit_size = max_(
            spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(outside), 1
        )
        capped_size = min_(unit_size, 2).astype(int)
        base_limit = p.base[capped_size]
        additional = max_(unit_size - 2, 0) * p.increment
        return resources <= base_limit + additional
