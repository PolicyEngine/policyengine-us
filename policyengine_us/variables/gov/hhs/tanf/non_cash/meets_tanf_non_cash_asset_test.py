from policyengine_us.model_api import *


class meets_tanf_non_cash_asset_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets asset test for TANF non-cash benefit"
    documentation = "Asset eligibility for TANF non-cash benefit for SNAP BBCE"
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
        person = spm_unit.members
        excluded = person("is_snap_resource_excluded_person", period)
        deposits = spm_unit.sum(
            where(
                excluded,
                0,
                add(person, period.this_year, limits.ne.countable_resources),
            )
        )
        # A household total entered directly can't be split by type, so any part
        # of it that the members' own assets don't explain counts in full.
        sources = parameters(period).gov.usda.snap.asset_test.sources
        total = spm_unit("snap_assets", period.this_year)
        members_total = add(spm_unit, period.this_year, sources)
        unexplained = where(
            np.isclose(total, members_total, rtol=1e-6), 0, total - members_total
        )
        ne_assets = where(spm_unit.all(excluded), 0, max_(deposits + unexplained, 0))
        assets = where(state == "NE", ne_assets, assets)
        asset_limit = limits.asset_limit[state]
        return assets <= asset_limit
