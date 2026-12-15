from policyengine_us.model_api import *
from policyengine_us.parameters.gov.hhs.medicaid.geography import aca_county_slcsp
from policyengine_us.variables.gov.aca.slspc.slcsp_age_curve_multiplier import (
    age_curve_factor,
)


def county_benchmark(household, year, source_year, state, area):
    """Return a separate match mask and age-40 cents in household order."""
    simulation = household.simulation
    if simulation.is_over_dataset:
        return None

    # Only user inputs count, even if a previous calculation cached a county.
    # In a mixed situation Core fills omitted entries with UNKNOWN or "".
    county_input = has_input_for_period(simulation, "county", year)
    fips_input = has_input_for_period(simulation, "county_fips", year)
    if not (county_input or fips_input):
        return None

    county = household("county", year).decode_to_str()
    fips = household("county_fips", year).astype(str)
    supplied = (county_input & (county != "UNKNOWN")) | (fips_input & (fips != ""))
    keys = pd.MultiIndex.from_arrays(
        [np.full(len(state), source_year), state, county, area.astype(str)]
    )
    matched = aca_county_slcsp.reindex(keys)
    cents = matched["age40_ehb_cents"].to_numpy()
    hit = (
        supplied
        & (state == household("state_code_str", year))
        & (county == household("county_str", year))
        & ((fips == "") | (fips == matched["county_fips"].to_numpy()))
        & np.isfinite(cents)
    )
    return hit, cents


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
        "age-curve multipliers retain this normalization. From 2026, use a "
        "county-wide age-40 EHB premium for an explicitly supplied county "
        "outside dataset simulations when available."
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
