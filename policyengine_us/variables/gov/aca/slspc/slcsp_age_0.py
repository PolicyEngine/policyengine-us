from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hhs.medicaid.geography import (
    aca_county_slcsp,
    aca_county_slcsp_by_fips,
    aca_county_slcsp_by_name,
)
from policyengine_us.tools.geography.county_helpers import state_fips_by_state_code
from policyengine_us.variables.gov.aca.slspc.slcsp_age_curve_multiplier import (
    age_curve_factor,
)


def county_benchmark(household, year, source_year, state, area):
    """Return a match mask and age-40 cents in household order."""
    simulation = household.simulation
    if simulation.is_over_dataset:
        return None

    def supplied(variable, values, default):
        """Which households gave this variable a value for this year.

        Skip values the model calculated or carried from another year. When
        only some households supply a variable, Core gives the others its
        default, so a supplied default counts as missing too.
        """
        if not has_input_for_period(simulation, variable, year):
            return np.zeros(len(state), dtype=bool)
        return values != default

    county = household("county", year).decode_to_str()
    fips = household("county_fips", year).astype(str)
    named = supplied("county", county, "UNKNOWN")
    coded = supplied("county_fips", fips, "")
    if not (named | coded).any():
        return None

    # Find the row by name or by FIPS code. A household that gives both must
    # get the same row from each.
    years = np.full(len(state), source_year)
    by_name = aca_county_slcsp_by_name.get_indexer(
        pd.MultiIndex.from_arrays([years, state, county])
    )
    by_fips = aca_county_slcsp_by_fips.get_indexer(
        pd.MultiIndex.from_arrays([years, state, fips])
    )
    row = np.where(named, by_name, by_fips)
    hit = (named | coded) & (row >= 0)
    hit &= ~(named & coded) | (by_name == by_fips)
    quote = aca_county_slcsp.iloc[row]

    # The model prices the household by state_code and slcsp_rating_area, so
    # the row must match both. If another household gives a county name and
    # this one gives only a FIPS code, county is UNKNOWN here and the model's
    # area is just the one it assigns to unknown counties. Check it only if
    # the household supplied it.
    area_supplied = supplied("slcsp_rating_area", area, 0)
    hit &= (quote["rating_area"].to_numpy() == area.astype(str)) | (
        (county == "UNKNOWN") & ~area_supplied
    )

    # Any other state or county field the household supplied must agree.
    state_fips = state_fips_by_state_code().astype(int).reindex(state).to_numpy()
    for variable, default, expected in (
        ("state_fips", 6, state_fips),
        ("state_name", "CA", state),
        ("state_code_str", "", state),
        ("county_str", "", quote["county"].to_numpy()),
    ):
        if has_input_for_period(simulation, variable, year):
            values = household(variable, year)
            if variable == "state_name":
                values = values.decode_to_str()
            hit &= (values == default) | (values == expected)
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
        "year. Keep the rating area's premium if its county, state or rating "
        "area inputs disagree. A supplied value equal to the input's default, "
        "such as state FIPS 6, counts as missing."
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
