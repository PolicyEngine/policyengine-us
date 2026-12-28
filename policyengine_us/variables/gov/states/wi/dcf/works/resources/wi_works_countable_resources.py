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
        # PDF pages 146, 148-149
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2602.pdf#page=146",
        "https://docs.legis.wisconsin.gov/code/register/2021/790b/insert/dcf101.pdf#page=5",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        liquid_assets = spm_unit("spm_unit_cash_assets", period)
        vehicle_value = spm_unit.household("household_vehicles_value", period)
        p = parameters(period).gov.states.wi.dcf.works.asset
        countable_vehicle = max_(vehicle_value - p.vehicle_exclusion, 0)
        return liquid_assets + countable_vehicle

    def formula_2011_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("wi_works_group_member", period)
        known = spm_unit("wi_works_group_is_known", period)
        liquid_assets = spm_unit("spm_unit_cash_assets", period)
        # A large excluded balance can erase cents from the unit total.
        # Sum the retained balances directly, keeping extra reported cash.
        bank = person("bank_account_assets", period)
        stock = person("stock_assets", period)
        bonds = person("bond_assets", period)
        cents = (
            np.round(bank.astype(np.float64) * 100)
            + np.round(stock.astype(np.float64) * 100)
            + np.round(bonds.astype(np.float64) * 100)
        )
        group_cash = spm_unit.sum(where(member, cents, 0))
        if has_input_for_period(spm_unit.simulation, "spm_unit_cash_assets", period):
            reported = np.round(liquid_assets.astype(np.float64) * 100)
            group_cash += max_(reported - spm_unit.sum(cents), 0)
        cash = where(known & spm_unit.any(~member), group_cash / 100, liquid_assets)
        available = person("wi_works_available_other_real_estate_equity", period)
        equity = spm_unit.sum(where(member, max_(available, 0), 0))
        vehicle_value = spm_unit.household("household_vehicles_value", period)
        p = parameters(period).gov.states.wi.dcf.works.asset
        countable_vehicle = max_(vehicle_value - p.vehicle_exclusion, 0)
        return cash + countable_vehicle + where(known, equity, 0)
