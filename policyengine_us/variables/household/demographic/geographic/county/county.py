from policyengine_us.model_api import *
from policyengine_core.simulations import Simulation
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)
from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    map_county_string_to_enum,
    readable_text,
    state_fips_by_state_code,
)


def latest_readable_county(simulation: Simulation):
    """Read the county from the latest input period this branch can use.

    Consider only periods whose first readable county is an input. Read
    each with this simulation's branch name, latest start first. Return
    ``None`` when no county input is readable.
    """
    holder = simulation.get_holder("county")
    known_periods = sorted(
        set(holder.get_input_periods(simulation.branch_name)),
        key=lambda known_period: (
            known_period.start,
            known_period.stop,
            str(known_period),
        ),
        reverse=True,
    )
    for known_period in known_periods:
        array = holder.get_array(known_period, simulation.branch_name)
        if array is not None:
            return array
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

        # When running over a dataset, use stored county data if available
        # (geographic variables like county are time-invariant for households)
        if simulation.is_over_dataset:
            stored_county = latest_readable_county(simulation)
            if stored_county is not None:
                return stored_county
            # No stored county: fall through to the county_fips mapping, so
            # datasets that store county_fips compute counties from it
            # instead of collapsing to first_county_in_state.

        # First look if county FIPS is provided; if so, map to county name
        county_fips: "pd.Series[str]" | None = household("county_fips", period)

        county_fips = readable_text(county_fips)
        known_fips = county_fips != ""
        # A dataset can retain a county code after a move. Only a state entered
        # for this year is evidence of a move. Core carries a state FIPS code
        # into later years, but not a state code, name or string, and the
        # default California is no evidence. A newer county code wins.
        state_entered = False
        if simulation.is_over_dataset and known_fips.any():
            entries = {
                name: simulation.get_holder(name).get_input_periods(
                    simulation.branch_name
                )
                for name in (
                    "county_fips",
                    "state_fips",
                    "state_code",
                    "state_name",
                    "state_code_str",
                )
            }
            newest = {
                name: max(
                    (
                        entry.start
                        for entry in entries[name]
                        if entry.start <= period.start
                    ),
                    default=None,
                )
                for name in ("county_fips", "state_fips")
            }
            state_entered = any(
                period in entries[name]
                for name in ("state_code", "state_name", "state_code_str")
            ) or (
                None not in newest.values()
                and newest["state_fips"] >= newest["county_fips"]
                # state_name can't read other codes, such as 3 or Guam's 66.
                and np.isin(
                    household("state_fips", period),
                    [*{*range(1, 57), 72} - {3, 7, 14, 43, 52}],
                ).all()
            )
        if state_entered:
            # A blank state string on one row says nothing about that row.
            state = readable_text(household("state_code_str", period))
            prefix = pd.Series(state).map(state_fips_by_state_code())
            codes = pd.Series(county_fips)
            foreign = (
                prefix.notna()
                & codes.str.fullmatch(r"[0-9]{5}")
                & (codes.str[:2] != prefix)
            )
            known_fips &= ~foreign.to_numpy()

        if not known_fips.any():
            return household("first_county_in_state", period)

        COUNTY_FIPS_DATASET: "pd.DataFrame" = load_county_fips_dataset()
        counties = pd.merge(
            pd.DataFrame({"county_fips": county_fips[known_fips]}),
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

        result = household("first_county_in_state", period)
        if not valid_fips.any():
            return result

        known_indices = np.where(known_fips)[0]
        result = np.array(result, copy=True)
        county_name = counties.loc[valid_fips, "county_name"]
        state_code = counties.loc[valid_fips, "state"]
        result[known_indices[valid_fips]] = map_county_string_to_enum(
            county_name,
            state_code,
        ).to_numpy()
        return result
