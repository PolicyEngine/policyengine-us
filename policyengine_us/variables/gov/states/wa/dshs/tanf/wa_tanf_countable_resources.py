from policyengine_us.model_api import *


class wa_tanf_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Countable resources for Washington TANF"
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-470-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-470-0045",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-470-0070",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        vehicle_count = spm_unit.household("household_vehicles_owned", period.this_year)
        vehicle_value = spm_unit.household("household_vehicles_value", period.this_year)
        vehicle_debt = spm_unit.household("household_vehicles_debt", period.this_year)

        # Washington counts some non-home real property, but current CPS
        # inputs do not distinguish homestead from other property. To avoid
        # counting the excluded home as a TANF resource, only liquid assets
        # and countable vehicle equity are modeled here until a non-homestead
        # property input exists.
        # Approximate the exclusion of one transportation vehicle by using
        # average equity for each additional vehicle.
        vehicle_equity = max_(vehicle_value - vehicle_debt, 0)
        average_vehicle_equity = vehicle_equity / max_(vehicle_count, 1)
        countable_vehicle_equity = average_vehicle_equity * max_(vehicle_count - 1, 0)
        return cash_assets + countable_vehicle_equity
