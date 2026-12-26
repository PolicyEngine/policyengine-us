from policyengine_us.model_api import *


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
        county = person.household("county_str", period.this_year)
        p = parameters(period).gov.states["in"].fssa.ccdf.rates.rate_region
        return select(
            [np.isin(county, p.urban_counties), np.isin(county, p.rural_counties)],
            [INCCDFRateRegion.URBAN, INCCDFRateRegion.RURAL],
            default=INCCDFRateRegion.MIXED,
        )
