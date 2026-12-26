from policyengine_us.model_api import *


class ar_tea_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arkansas TEA resources eligible"
    definition_period = MONTH
    reference = (
        # 20 CAR § 502-417, PDF pages 80-81.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=80",
        # Manual § 2270, PDF pages 57-58.
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=57",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.resources
        year = period.this_year
        person = spm_unit.members
        # Amounts are stored in single precision, so work in whole cents.
        cash = np.round(spm_unit("spm_unit_cash_assets", year).astype(float), 2)
        own_assets = add(
            person, year, ["bank_account_assets", "stock_assets", "bond_assets"]
        )
        outside = ~person("ar_tea_income_and_resources_count", period)
        outside_assets = spm_unit.sum(
            where(outside, np.round(own_assets.astype(float), 2), 0)
        )
        vehicles = max_(spm_unit("ar_tea_countable_vehicle_value", period), 0)
        resources = cash - outside_assets + np.round(vehicles.astype(float), 2)
        return np.round(resources, 2) <= p.limit
