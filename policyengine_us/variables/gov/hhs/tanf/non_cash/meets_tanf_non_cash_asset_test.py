from policyengine_us.model_api import *


def storage_error(amount):
    """How far a stored amount can be from the one entered. A 32-bit number holds
    every cent up to $131,072. Above that it is off by up to half a step."""
    step = np.spacing(np.abs(amount).astype(np.float32)).astype(np.float64)
    return np.where(step < 0.01, 0, step / 2)


def exact_amount(amount):
    """The amount to the cent, or the stored number where cents are lost."""
    stored = amount.astype(np.float64)
    return np.where(storage_error(amount) == 0, np.round(stored, 2), stored)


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
        # Totals are stored as float32, so compare whole cents with the limit.
        assets = round_to_cents(assets + where(state == "TX", tx_vehicle_value, 0))
        # Nebraska's limit covers cash and deposit accounts only. Adding those up
        # keeps the cents that subtracting stocks from the total would lose.
        person = spm_unit.members
        excluded = person("is_snap_resource_excluded_person", period)

        def amounts(sources):
            return [person(source, period.this_year) for source in sources]

        counted = sum(exact_amount(x) for x in amounts(limits.ne.countable_resources))
        ne_assets = spm_unit.sum(where(excluded, 0, counted))
        if has_input_for_period(spm_unit.simulation, "snap_assets", period.this_year):
            # A household total entered directly can't be split by type, so any
            # part that the members' own assets don't explain counts in full.
            # Core gives households without an entry a zero, so zero is a blank.
            total = spm_unit("snap_assets", period.this_year)
            owned = amounts(parameters(period).gov.usda.snap.asset_test.sources)
            explained = spm_unit.sum(sum(exact_amount(x) for x in owned))
            # The members explain the whole total if storing their sum would give
            # the number that is stored for the total. A member's amount above
            # $131,072 can itself be off by half a step, so allow for that.
            slack = spm_unit.sum(sum(storage_error(x) for x in owned))
            matches = (np.round(explained - slack, 7).astype(np.float32) <= total) & (
                total <= np.round(explained + slack, 7).astype(np.float32)
            )
            unexplained = exact_amount(total) - explained
            ne_assets = ne_assets + where((total == 0) | matches, 0, unexplained)
        ne_assets = np.round(max_(ne_assets, 0), 2)
        ne_assets = where(spm_unit.all(excluded), 0, ne_assets)
        assets = where(state == "NE", ne_assets, assets)
        asset_limit = limits.asset_limit[state]
        # Louisiana (from November 15, 2026) applies the federal SNAP resource
        # limits, which depend on whether the household has an elderly or
        # disabled member, to BBCE households.
        return where(
            (state == "LA") & limits.la.uses_snap_asset_limit,
            spm_unit("meets_snap_asset_test", period),
            assets <= asset_limit,
        )
