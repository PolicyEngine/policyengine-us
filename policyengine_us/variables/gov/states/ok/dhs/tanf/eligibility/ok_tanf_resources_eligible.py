from policyengine_us.model_api import *


class ok_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os56.pdf#page=115",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-1.pdf#page=5",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        return np.round(cash_assets.astype(np.float64), 2) <= p.limit

    def formula_1997_09_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.resources
        year = period.this_year
        cash_assets = max_(spm_unit("spm_unit_cash_assets", year), 0)
        other_vehicle_equity = max_(spm_unit("ok_tanf_other_vehicle_equity", year), 0)
        primary_vehicle_equity = spm_unit("ok_tanf_primary_vehicle_equity", year)

        # A household total cannot establish ownership across separate cases.
        single_case = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        household_equity = spm_unit.household("household_vehicles_equity", year)
        primary_vehicle_equity = where(
            primary_vehicle_equity == -1,
            where(single_case, household_equity - other_vehicle_equity, 0),
            primary_vehicle_equity,
        )

        countable_primary_equity = max_(
            primary_vehicle_equity - p.vehicle_equity_exclusion, 0
        )
        resources = (
            cash_assets.astype(np.float64)
            + countable_primary_equity
            + other_vehicle_equity
        )
        return np.round(resources, 2) <= p.limit
