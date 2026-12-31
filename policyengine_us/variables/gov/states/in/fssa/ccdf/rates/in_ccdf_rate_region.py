from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)

entry_or_calculated = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates._child_entries"
).entry_or_calculated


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

    def formula_2025_10_01(person, period, parameters):
        # Rates follow the provider's county. Use the family's county unless
        # the provider's region is supplied for this child.
        return INCCDFRateRegion.encode(household_region(person, period, parameters))


def household_region(person, period, parameters):
    # The mixed group stands for a household with no county entered.
    county = entered_county_str(person.household, period)
    # The groups began on October 5, 2025.
    effective = max(str(period.start), "2025-10-05")
    p = parameters(effective).gov.states["in"].fssa.ccdf.rates.rate_region
    return np.select(
        [np.isin(county, p.urban_counties), np.isin(county, p.rural_counties)],
        ["URBAN", "RURAL"],
        default="MIXED",
    )


def provider_region(person, period, parameters):
    return entry_or_calculated(
        person,
        "in_ccdf_rate_region",
        period,
        lambda: household_region(person, period, parameters),
    )
