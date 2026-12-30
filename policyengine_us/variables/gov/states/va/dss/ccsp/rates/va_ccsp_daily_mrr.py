from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.rates.va_ccsp_care_age_group import (
    first_school_age_year,
)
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
    # PDF pages 83, 87, 123, 143-158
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
        region, county, payable = _provider_location(person, period, p.ready_region)
        is_center, age_group = _care_type(person, year)
        if period.start >= (2023, 8, 1):
            age_group = _monthly_group(person, period, age_group, p.care_age_group)
        center_full_day_rate = _center_rate(
            p.center[region][age_group], p.center_full_day_locality, county, age_group
        )
        full_day_rate = where(
            is_center, center_full_day_rate, p.family_day_home[region]
        )
        center_part_day_rate = _center_rate(
            p.center_part_day[region][age_group],
            p.center_part_day_locality,
            county,
            age_group,
        )
        part_day_rate = where(
            is_center, center_part_day_rate, p.family_day_home_part_day[region]
        )
        is_full_day = person("va_ccsp_is_full_day", year)
        return where(payable, where(is_full_day, full_day_rate, part_day_rate), 0)


def _care_type(person, year):
    provider_type = person("va_ccsp_provider_type", year)
    age_group = person("va_ccsp_care_age_group", year)
    return provider_type == provider_type.possible_values.CENTER, age_group


def _monthly_group(person, period, annual, age_groups):
    # Guidance Manual p. 81. Leave the cached yearly group unchanged.
    year = period.this_year
    age_months = person("age", year) * MONTHS_IN_YEAR
    start = person("va_ccsp_kindergarten_start_month", year)
    current = period.start.year * 100 + period.start.month
    in_range = first_school_age_year(age_months, age_groups)
    use_date = in_range & (start != 0)
    # January through June belong to the school year that began last August.
    school_year = start // 100 - (start % 100 <= 6)
    school_rate = use_date & (current >= school_year * 100 + 8)
    if period.start.month >= 8:
        # Without a date, leave exact age five at its annual classification.
        past_fifth = age_months > next(reversed(age_groups.thresholds), np.inf)
        school_rate |= in_range & (start == 0) & past_fifth
    group = annual.copy()
    group[use_date & ~school_rate] = annual.possible_values.PRESCHOOL.index
    group[school_rate] = annual.possible_values.SCHOOL_AGE.index
    return group


def _provider_location(person, period, ready_regions):
    year = period.this_year
    provider_county = person("va_ccsp_provider_county", period)
    household_county = person.household("county_str", year)
    household_region = person.household("va_ccsp_ready_region", year)
    known_provider_county = provider_county != County.UNKNOWN
    county = where(
        known_provider_county, provider_county.decode_to_str(), household_county
    )
    provider_region = ready_region_for_county(county, ready_regions)
    region = household_region.possible_values.encode(
        where(known_provider_county, provider_region, household_region.decode())
    )
    # An unspecified vendor uses the household fallback. A known vendor
    # outside Virginia cannot participate (guidance manual, p. 123).
    payable = ~known_provider_county | np.char.endswith(county.astype(str), "_VA")
    return region, county, payable


def _center_rate(standard, rates, county, age_group):
    result = np.array(standard, copy=True)
    for locality in rates:
        in_locality = county == locality
        for age in rates[locality]:
            matches = in_locality & (age_group == age_group.possible_values[age])
            result[matches] = rates[locality][age]
    return result
