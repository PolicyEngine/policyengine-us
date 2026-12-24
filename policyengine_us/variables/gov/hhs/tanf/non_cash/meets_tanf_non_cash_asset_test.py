from policyengine_us.model_api import *


class meets_tanf_non_cash_asset_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets asset test for TANF non-cash benefit"
    documentation = (
        "Asset eligibility for TANF non-cash benefit for SNAP BBCE. In Nebraska "
        "this reads each member's accounts, or `snap_assets` if it is entered for "
        "the household. It doesn't read an entered `snap_countable_resources`."
    )
    definition_period = MONTH

    def formula(spm_unit, period, parameters):
        assets = spm_unit("snap_countable_resources", period)
        state = spm_unit.household("state_code_str", period)
        limits = parameters(period).gov.hhs.tanf.non_cash
        vehicle_value = spm_unit.household("household_vehicles_value", period)
        vehicles_owned = spm_unit.household("household_vehicles_owned", period)
        # Preserve the historical one-vehicle assumption when vehicle value is
        # provided without a vehicle count.
        vehicle_count = max_(vehicles_owned, vehicle_value > 0)
        vehicle_exemption = where(
            vehicle_count > 0,
            limits.tx_vehicle_exemption
            + max_(vehicle_count - 1, 0) * limits.tx_additional_vehicle_exemption,
            0,
        )
        tx_vehicle_value = max_(vehicle_value - vehicle_exemption, 0)
        assets = assets + where(state == "TX", tx_vehicle_value, 0)
        # Nebraska's limit covers cash and deposit accounts only. Adding those up
        # keeps the cents that subtracting stocks from the total would lose.
        # Balances are stored as 32-bit numbers, so add them in 64 bits and round
        # the sum to the cent.
        person = spm_unit.members
        excluded = person("is_snap_resource_excluded_person", period)
        counted = add(person, period.this_year, limits.ne.countable_resources)
        ne_assets = spm_unit.sum(where(excluded, 0, counted.astype(np.float64)))
        if has_input_for_period(spm_unit.simulation, "snap_assets", period.this_year):
            # A household total entered directly can't be split by type, so any
            # part that the members' own assets don't explain counts in full.
            # Core gives households without an entry a zero, so zero is a blank.
            total = spm_unit("snap_assets", period.this_year)
            sources = parameters(period).gov.usda.snap.asset_test.sources
            explained = spm_unit.sum(
                add(person, period.this_year, sources).astype(np.float64)
            )
            unexplained = total.astype(np.float64) - explained
            # Storage blurs a large total by up to one step of a 32-bit number,
            # which passes a cent above $131,072.
            storage_step = max_(np.spacing(np.abs(total).astype(np.float32)), 0.005)
            is_noise = np.abs(unexplained) <= storage_step
            ne_assets = ne_assets + where((total == 0) | is_noise, 0, unexplained)
        ne_assets = np.round(max_(ne_assets, 0), 2)
        ne_assets = where(spm_unit.all(excluded), 0, ne_assets)
        assets = where(state == "NE", ne_assets, assets)
        asset_limit = limits.asset_limit[state]
        return assets <= asset_limit
