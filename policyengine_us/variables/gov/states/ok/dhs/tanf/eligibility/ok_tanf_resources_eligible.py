from policyengine_us.model_api import *


class ok_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF resources eligible"
    definition_period = MONTH
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-1.pdf#page=5"
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return resources <= p.limit

    def formula_2023_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        vehicle_equity = spm_unit.household(
            "household_vehicles_equity", period.this_year
        )
        # Apply one exclusion to total equity because the input combines all vehicles.
        countable_vehicle_equity = max_(vehicle_equity - p.vehicle_equity_exclusion, 0)
        resources = np.round(cash_assets + countable_vehicle_equity, 2)
        return resources <= p.limit
