from policyengine_us.model_api import *


class nv_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF resources eligible"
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
        unit_equity = spm_unit("nv_tanf_real_property_equity", period)
        single_unit = spm_unit.nb_persons() == spm_unit.household(
            "household_size", year
        )
        other_equity = spm_unit.household("household_other_real_estate_equity", year)
        rental_equity = spm_unit.household("household_rental_property_equity", year)
        household_equity = where(
            single_unit, max_(0, other_equity) + max_(0, rental_equity), 0
        )
        equity = where(unit_equity >= 0, unit_equity, household_equity)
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
