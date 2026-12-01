from policyengine_us.model_api import *


class az_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arizona TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://des.az.gov/sites/default/files/dl/tanf_state_plan_oct_2023.pdf#page=20",
        "https://dbmefaapolicy.azdes.gov/FAA4/Real_Property_-_Not_for_Sale.html",
        "https://dbmefaapolicy.azdes.gov/FAA6/Maximum_CA_Resource_Limit.html",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.tanf.resources
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return resources <= p.limit

    def formula_1997_08_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.tanf.resources
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        # Treat reported non-home equity as available. The asset input has
        # no information about sale efforts or whether property produces income.
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        resources = np.round((cash_assets + real_estate_equity).astype(np.float64), 2)
        return resources <= p.limit
