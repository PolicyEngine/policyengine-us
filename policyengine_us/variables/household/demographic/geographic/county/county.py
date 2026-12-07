from policyengine_us.model_api import *
from policyengine_core.simulations import Simulation
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)
from policyengine_us.tools.geography.block_resolver import (
    OUTLYING_TERRITORY_STATE_FIPS,
    resolve_block_geoid,
)
from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    map_county_string_to_enum,
)


def latest_readable_county(simulation: Simulation, max_period=None):
    """The latest stored ``county`` INPUT this simulation can read (never a calculated cache).

    The holder lists the periods of every array in its storage, whichever
    branch stored them. A branch reused for a later year holds its own values
    for earlier years, which only a read with its branch name finds, so read
    each period as this simulation would (its own value, then its ancestors',
    then the default branch's), latest start first. Returns ``None`` when no
    stored input period is readable.
    """
    from policyengine_us.tools.period_branch import _input_keys

    holder = simulation.get_holder("county")
    input_keys = _input_keys(simulation)
    is_input_fn = getattr(holder, "_is_input", None)
    visible_branches = simulation._get_visible_branch_names()
    known_periods = sorted(
        (
            kp
            for kp in set(holder.get_known_periods())
            if max_period is None or kp.start <= max_period.start
        ),
        key=lambda known_period: (
            known_period.start,
            known_period.stop,
            str(known_period),
        ),
        reverse=True,
    )
    for known_period in known_periods:
        for branch in visible_branches:
            array = holder._get_array_from_storage(known_period, branch)
            if array is None:
                continue
            if ("county", branch, known_period) in input_keys and (
                is_input_fn is None or is_input_fn(known_period, branch)
            ):
                return array
            break
    return None


class county(Variable):
    value_type = Enum
    possible_values = County
    default_value = County.UNKNOWN
    entity = Household
    label = "County"
    definition_period = YEAR

    def formula(household, period, parameters):
        simulation: Simulation = household.simulation

        # When running over a legacy dataset without block_geoid, use stored
        # county INPUT data if available (never calculated caches).
        if simulation.is_over_dataset:
            block_arr = np.asarray(household("block_geoid", period)).astype(str)
            if not np.any(np.char.strip(block_arr) != ""):
                stored_county = latest_readable_county(simulation, max_period=period)
                if stored_county is not None:
                    return stored_county

        raw_fips_arr = np.asarray(household("county_fips", period)).astype(str)
        state_fips_arr = np.asarray(household("state_fips", period), dtype=np.int64)
        normalized_fips = []
        for raw_val, sf in zip(raw_fips_arr.tolist(), state_fips_arr.tolist()):
            val = raw_val.strip()
            if not val or val in ("0", "000", "00000", "nan", "None"):
                normalized_fips.append("")
            elif val.isdigit():
                iv = int(val)
                if iv <= 0:
                    normalized_fips.append("")
                elif len(val) <= 3 and sf > 0:
                    # Legacy CPS datasets store 1-3 digit county components
                    # (e.g. 97 in Indiana -> 18097, 31 in Maryland -> 24031).
                    normalized_fips.append(f"{int(sf):02d}{iv:03d}")
                else:
                    normalized_fips.append(val.zfill(5))
            else:
                normalized_fips.append(val)
        county_fips_arr = np.array(normalized_fips, dtype=object)
        known_fips = county_fips_arr != ""
        if not known_fips.all():
            # Legacy datasets that store empty county_fips alongside state_fips
            # resolve missing rows to each state's first populated block county.
            for sf in np.unique(state_fips_arr[~known_fips]).tolist():
                if sf in OUTLYING_TERRITORY_STATE_FIPS or sf <= 0:
                    continue
                try:
                    cf = resolve_block_geoid({"state_fips": int(sf)}).county_fips
                except ValueError:
                    continue
                fill = (~known_fips) & (state_fips_arr == sf)
                county_fips_arr[fill] = cf
            known_fips = county_fips_arr != ""
        unknown_index = County._member_names_.index("UNKNOWN")
        if not known_fips.any():
            return np.full(len(county_fips_arr), unknown_index, dtype=int)

        COUNTY_FIPS_DATASET: "pd.DataFrame" = load_county_fips_dataset()
        counties = pd.merge(
            pd.DataFrame({"county_fips": county_fips_arr[known_fips]}),
            COUNTY_FIPS_DATASET,
            on="county_fips",
            how="left",
        )
        valid_fips = counties["county_name"].notna().to_numpy()
        if known_fips.all() and valid_fips.all():
            return map_county_string_to_enum(
                counties["county_name"],
                counties["state"],
            ).to_numpy()

        result = np.full(len(county_fips_arr), unknown_index, dtype=int)
        if not valid_fips.any():
            return result

        known_indices = np.where(known_fips)[0]
        county_name = counties.loc[valid_fips, "county_name"]
        state_code = counties.loc[valid_fips, "state"]
        result[known_indices[valid_fips]] = map_county_string_to_enum(
            county_name,
            state_code,
        ).to_numpy()
        return result
