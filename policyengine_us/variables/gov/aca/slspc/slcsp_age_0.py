from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hhs.medicaid.geography import (
    aca_county_slcsp,
    aca_county_slcsp_index,
)
from policyengine_us.variables.gov.aca.slspc.slcsp_age_curve_multiplier import (
    age_curve_factor,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)


def county_benchmark(household, year, source_year, state, area):
    """Return which households get their county's price, and its age-40 cents."""
    simulation = household.simulation
    if simulation.is_over_dataset:
        return None

    def supplied(variable, missing):
        """Which households gave this variable a value for this year.

        Skip values the model calculated or carried from another year. When
        only some households supply a variable, Core gives the others its
        default.
        """
        # Read the value first. Core then recalculates this price when a branch
        # supplies the variable later.
        value = household(variable, year)
        if not has_input_for_period(simulation, variable, year):
            return np.zeros(len(state), dtype=bool)
        return value != missing

    named = supplied("county", County.UNKNOWN) | supplied("county_str", "")
    coded = supplied("county_fips", "")
    if not (named | coded).any():
        return None

    # Look up the state and county that the model uses for the household
    # everywhere else.
    county = household_county_str(household, year)
    row = aca_county_slcsp_index.get_indexer(
        pd.MultiIndex.from_arrays([np.full(len(state), source_year), state, county])
    )
    quote = aca_county_slcsp.iloc[row]
    # The model uses the state's first county for a FIPS code it doesn't
    # recognize, so a code without a name has to match the row's code.
    fips = household("county_fips", year).astype(str)
    coded = coded & (quote["county_fips"].to_numpy() == fips)
    # A household can set its own rating area, which then sets its price.
    same_area = quote["rating_area"].to_numpy() == area.astype(str)
    hit = (row >= 0) & (named | coded) & same_area
    return hit, quote["age40_ehb_cents"].to_numpy()


class slcsp_age_0(Variable):
    value_type = float
    entity = Household
    label = "Second-lowest ACA silver-plan for a person aged 0"
    unit = USD
    definition_period = MONTH
    documentation = (
        "The benchmark premium in the model's 2018 age-zero normalization. "
        "For 2014 through 2017, estimate each rating area's premium from its "
        "2018 value times the national benchmark index ratio. Historical "
        "age-curve multipliers retain this normalization. From 2026, outside "
        "dataset simulations, use the county's age-40 EHB premium for a "
        "household that supplies a covered county's name or FIPS code for the "
        "year, unless it sets a different rating area."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#b-3-B",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title26-vol1/pdf/CFR-2025-title26-vol1-sec1-36B-3.pdf#page=3",
        "https://www.kff.org/affordable-care-act/state-indicator/marketplace-average-benchmark-premiums/",
        "https://www.kff.org/interactive/subsidy-calculator/",
    )

    def formula_2014(household, period, parameters):
        state_code = household("state_code", period)
        rating_area = household("slcsp_rating_area", period)
        known = rating_area > 0
        safe_rating_area = where(known, rating_area, 1)
        base = parameters("2018-01-01").gov.aca
        cost = base.state_rating_area_cost[state_code][safe_rating_area]
        index = parameters(period).gov.aca.benchmark_premium_uprating
        return where(known, cost * index / base.benchmark_premium_uprating, 0)

    def formula_2018(household, period, parameters):
        # Get state code and rating area
        state_code = household("state_code", period)
        rating_area = household("slcsp_rating_area", period)

        # Access the baseline costs from parameters
        p = parameters(period).gov.aca

        # Rating area 0 means unknown (e.g. no zip code data available)
        known = rating_area > 0
        safe_rating_area = where(known, rating_area, 1)
        cost = p.state_rating_area_cost[state_code][safe_rating_area]
        return where(known, cost, 0)

    def formula_2026(household, period, parameters):
        state_code = household("state_code", period)
        rating_area = household("slcsp_rating_area", period)
        known = rating_area > 0
        safe_rating_area = where(known, rating_area, 1)
        p = parameters(period).gov.aca
        fallback = p.state_rating_area_cost[state_code][safe_rating_area]

        year = period.start.year
        source_year = min(year, 2027)
        state = state_code.decode_to_str()
        quote = county_benchmark(
            household, period.this_year, source_year, state, rating_area
        )
        if quote is None:
            return where(known, fallback, 0)

        hit, cents = quote
        source = parameters(f"{source_year}-01-01").gov.aca
        # Preserve full precision. NY and VT have an adult factor of one
        # and retain their separate family tiers.
        factor = age_curve_factor(source.age_curves, state, np.full(len(state), 40))
        base = cents / 100 / factor
        if year > source_year:
            # The area's parameter already carries its own uprating.
            base *= p.benchmark_premium_uprating / source.benchmark_premium_uprating
        return where(known, where(hit, base, fallback), 0)
