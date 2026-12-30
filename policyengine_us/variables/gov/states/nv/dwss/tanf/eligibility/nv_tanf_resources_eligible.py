from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.tanf.nv_tanf_standard_unit_size import (
    nv_tanf_has_other_adult_or_parent,
)


class nv_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF resources eligible"
    documentation = (
        "Real property coverage begins in January 2021, the first full month "
        "of the plan effective December 31, 2020. Earlier months model cash "
        "only because earlier property rules have not been verified. "
        "From August 2025, the savings of an adult outside the case do not count."
    )
    definition_period = MONTH
    reference = (
        # PDF pages 2–3, 7, and 11–13.
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-500-resources-nov-24-ada.pdf#page=3",
        # PDF pages 3 and 16. The plan took effect December 31, 2020.
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=16",
        "https://www.dss.nv.gov/access-nv/eligibility-payments-manual/tanf-faq-eligibility-criteria/criteria-rs/",
    )
    defined_for = StateCode.NV

    def formula_2021_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.resource_limit
        year = period.this_year
        cash = spm_unit("spm_unit_cash_assets", year)
        # A-520 sets the limit "per TANF assistance unit". An adult outside the
        # case brings no savings into it. A sole caregiver stays, as in the size.
        person = spm_unit.members
        others = nv_tanf_has_other_adult_or_parent(spm_unit, period, parameters)
        outside = person("nv_tanf_exclude_outside_earnings", period) & spm_unit.project(
            others
        )
        if outside.any():
            own = add(
                person, year, ["bank_account_assets", "stock_assets", "bond_assets"]
            )
            # A total entered for the unit doesn't say whose savings they are.
            explained = np.abs(spm_unit.sum(own) - cash) < 1
            inside = spm_unit.sum(where(outside, 0, own))
            cash = where(spm_unit.any(outside) & explained, inside, cash)
        unit_equity = spm_unit("nv_tanf_real_property_equity", period)
        # Household net balances cannot identify unavailable shares or
        # separate underwater parcels (A-513–514 and A-542).
        annual_equity = spm_unit("nv_tanf_annual_real_property_equity", year)
        equity = where(unit_equity >= 0, unit_equity, annual_equity)
        exempt_equity = max_(0, spm_unit("nv_tanf_exempt_real_property_equity", period))
        assets = cash + max_(0, equity - exempt_equity)
        # Compare the resource total in whole cents.
        return np.round(np.asarray(assets, dtype=np.float64), 2) <= p.amount

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.resource_limit
        # Nevada excludes the home and up to two vehicles, so use liquid
        # financial assets explicitly until those vehicle exclusions are
        # modeled separately.
        assets = spm_unit("spm_unit_cash_assets", period.this_year)
        return assets <= p.amount
