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
        own_assets = 0
        for asset in ["bank_account_assets", "stock_assets", "bond_assets"]:
            own_assets = own_assets + np.round(person(asset, year).astype(float), 2)
        counts = person("ar_tea_income_and_resources_count", period)
        if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", year):
            total = np.round(spm_unit("spm_unit_cash_assets", year).astype(float), 2)
            cash = total - spm_unit.sum(where(counts, 0, own_assets))
        else:
            # A total of everybody's assets can lose the cents of a small amount
            # next to a large one, so add up only the ones that count.
            cash = spm_unit.sum(where(counts, own_assets, 0))
        vehicles = max_(spm_unit("ar_tea_countable_vehicle_value", period), 0)
        resources = cash + np.round(vehicles.astype(float), 2)
        return np.round(resources, 2) <= p.limit
