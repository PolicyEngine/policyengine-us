from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.rates.va_ccsp_ready_region import (
    ready_region_for_county,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


class va_ccsp_daily_mrr(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Virginia CCSP daily maximum reimbursable rate"
    defined_for = StateCode.VA
    # PDF pages 83, 87, 143-158
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=83"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.va.dss.ccsp.maximum_reimbursement_rate
        year = period.this_year
        region = person.household("va_ccsp_ready_region", year)
        is_center, age_group = _care_type(person, year)
        full_day_rate = where(
            is_center, p.center[region][age_group], p.family_day_home[region]
        )
        is_full_day = person("va_ccsp_is_full_day", year)
        return where(is_full_day, full_day_rate, full_day_rate * p.part_day_factor)

    def formula_2023_07_01(person, period, parameters):
        p = parameters(period).gov.states.va.dss.ccsp.maximum_reimbursement_rate
        year = period.this_year
        region, county_indices = _provider_location(person, period, p.ready_region)
        is_center, age_group = _care_type(person, year)
        full_day_rate = where(
            is_center, p.center[region][age_group], p.family_day_home[region]
        )
        standard_center_rate = p.center_part_day[region][age_group]
        locality_rate = _local_center_part_day_rate(
            p.center_part_day_locality, county_indices, age_group
        )
        center_part_day_rate = where(
            locality_rate > 0, locality_rate, standard_center_rate
        )
        part_day_rate = where(
            is_center, center_part_day_rate, p.family_day_home_part_day[region]
        )
        is_full_day = person("va_ccsp_is_full_day", year)
        return where(is_full_day, full_day_rate, part_day_rate)


def _care_type(person, year):
    provider_type = person("va_ccsp_provider_type", year)
    age_group = person("va_ccsp_care_age_group", year)
    return provider_type == provider_type.possible_values.CENTER, age_group


def _provider_location(person, period, ready_regions):
    year = period.this_year
    provider_county = person("va_ccsp_provider_county", period)
    household_county = person.household("county", year)
    household_region = person.household("va_ccsp_ready_region", year)
    known_provider_county = provider_county != County.UNKNOWN
    county_indices = where(
        known_provider_county, np.asarray(provider_county), np.asarray(household_county)
    )
    provider_region = ready_region_for_county(
        provider_county.decode_to_str(), ready_regions
    )
    region = household_region.possible_values.encode(
        where(known_provider_county, provider_region, household_region.decode())
    )
    return region, county_indices


def _local_center_part_day_rate(rates, county_indices, age_group):
    age_groups = age_group.possible_values
    # Zero marks cells that use the standard regional rate.
    rates_by_county = np.zeros((len(County), len(age_groups)))
    for county in rates:
        for age in rates[county]:
            rates_by_county[County[county].index, age_groups[age].index] = rates[
                county
            ][age]
    return rates_by_county[county_indices, np.asarray(age_group)]
