from policyengine_us.model_api import *


class wi_works_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wisconsin Works countable resources"
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    reference = (
        "https://docs.legis.wisconsin.gov/document/statutes/49.145(3)(a)",
        # PDF pages 148-149
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2602.pdf#page=148",
        "https://docs.legis.wisconsin.gov/code/register/2021/790b/insert/dcf101.pdf#page=5",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        liquid_assets = spm_unit("spm_unit_cash_assets", period)
        vehicle_value = spm_unit.household("household_vehicles_value", period)
        p = parameters(period).gov.states.wi.dcf.works.asset
        countable_vehicle = max_(vehicle_value - p.vehicle_exclusion, 0)
        other_real_estate = spm_unit.household(
            "household_other_real_estate_equity", period
        )
        return liquid_assets + countable_vehicle + other_real_estate
