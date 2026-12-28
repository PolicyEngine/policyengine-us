from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)


class INCCDFRateRegion(Enum):
    URBAN = "Urban"
    MIXED = "Mixed"
    RURAL = "Rural"


class in_ccdf_rate_region(Variable):
    value_type = Enum
    entity = Person
    possible_values = INCCDFRateRegion
    default_value = INCCDFRateRegion.MIXED
    definition_period = MONTH
    defined_for = StateCode.IN
    label = "Indiana CCDF provider reimbursement region"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/6399-Indiana-3-Region-Classification_v3.pdf#page=2",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=13",
    )

    def formula_2025_10_05(person, period, parameters):
        # Rates follow the provider's county. Use the family's county unless
        # the provider's region is supplied for this child.
        return INCCDFRateRegion.encode(household_region(person, period, parameters))


def household_region(person, period, parameters):
    # The mixed group stands for a household with no county entered.
    county = entered_county_str(person.household, period)
    p = parameters(period).gov.states["in"].fssa.ccdf.rates.rate_region
    return np.select(
        [np.isin(county, p.urban_counties), np.isin(county, p.rural_counties)],
        ["URBAN", "RURAL"],
        default="MIXED",
    )


def provider_region(person, period, parameters):
    name = "in_ccdf_rate_region"
    region = person(name, period)
    simulation = person.simulation
    if not has_input_for_period(simulation, name, period):
        return region

    # Core fills omitted siblings with MIXED when one child has an override.
    # Only individual records distinguish that default from an explicit MIXED.
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people")
    if not people or person.count % len(people):
        return region

    supplied = []
    for record in people.values():
        value = (record or {}).get(name)
        if isinstance(value, dict):
            year = period.start.year
            value = value.get(str(period), value.get(str(year), value.get(year)))
        supplied.append(value is not None)
    if not any(supplied) or all(supplied):
        return region
    return np.where(
        np.tile(supplied, person.count // len(people)),
        region.decode_to_str(),
        household_region(person, period, parameters),
    )
