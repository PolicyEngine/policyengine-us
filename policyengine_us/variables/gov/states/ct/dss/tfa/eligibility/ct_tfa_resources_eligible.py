from policyengine_us.model_api import *


class ct_tfa_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Eligible for Connecticut Temporary Family Assistance (TFA) due to resources"
    )
    definition_period = MONTH
    reference = (
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm8---special-programs-saga-jobs-first-program/8550_15.doc?rev=cfa5e404b9254f7e8d87c07c46563c6f",
    )
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.resource
        assets = spm_unit("spm_unit_cash_assets", period.this_year)
        return assets <= p.limit

    def formula_2017_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.resource
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        cash_assets = np.round(cash_assets.astype(np.float64), 2)
        vehicle_equity = spm_unit.household(
            "household_vehicles_equity", period.this_year
        )
        countable_vehicle_equity = max_(vehicle_equity - p.vehicle_equity_exclusion, 0)
        assets = cash_assets + countable_vehicle_equity
        return np.round(assets, 2) <= p.limit
