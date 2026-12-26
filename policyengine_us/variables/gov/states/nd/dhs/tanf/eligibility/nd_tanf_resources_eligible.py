from policyengine_us.model_api import *


# The unit's total is stored in single precision. One that the model adds up can differ
# from the sum of its members' assets by a few storage steps, an entered one by half a
# step.
MAX_STORAGE_STEPS = 4
MAX_STORAGE_STEPS_ENTERED = 0.5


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
        # Add up each member's assets in double precision. Beside $300,000 of somebody
        # who is left out, the unit's total can lose the cent that decides.
        year = period.this_year
        bank_accounts = person("bank_account_assets", year).astype(np.float64)
        own_assets = (
            bank_accounts + person("stock_assets", year) + person("bond_assets", year)
        )
        total = spm_unit("spm_unit_cash_assets", year)
        unit_only = total.astype(np.float64) - spm_unit.sum(own_assets)
        entered = has_input_for_period(
            spm_unit.simulation, "spm_unit_cash_assets", year
        )
        steps = MAX_STORAGE_STEPS_ENTERED if entered else MAX_STORAGE_STEPS
        storage_error = steps * np.spacing(np.abs(total))
        unit_only = where(np.abs(unit_only) <= storage_error, 0, unit_only)
        cash_assets = spm_unit.sum(where(outside, 0, own_assets)) + unit_only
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
