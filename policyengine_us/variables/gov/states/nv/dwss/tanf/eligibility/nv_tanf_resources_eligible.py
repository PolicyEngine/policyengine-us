from policyengine_us.model_api import *


class nv_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF resources eligible"
    definition_period = MONTH
    reference = (
        # PDF pages 3 and 11.
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-500-resources-nov-24-ada.pdf#page=3",
        "https://dss.nv.gov/TANF/TANF_FAQ-Eligibility_Criteria-R/S/",
    )
    defined_for = StateCode.NV

    def formula_2024_11_14(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.resource_limit
        year = period.this_year
        assets = spm_unit("spm_unit_cash_assets", year) + spm_unit.household(
            "household_other_real_estate_equity", year
        )
        # Compare the resource total in whole cents.
        return np.round(np.asarray(assets, dtype=np.float64), 2) <= p.amount

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.resource_limit
        # Nevada excludes the home and up to two vehicles, so use liquid
        # financial assets explicitly until those vehicle exclusions are
        # modeled separately.
        assets = spm_unit("spm_unit_cash_assets", period.this_year)
        return assets <= p.amount
