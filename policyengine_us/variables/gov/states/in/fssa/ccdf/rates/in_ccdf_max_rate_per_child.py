from policyengine_us.model_api import *


class in_ccdf_max_rate_per_child(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Indiana CCDF maximum monthly reimbursement rate per child"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible_child"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=41",
        "https://www.in.gov/fssa/carefinder/files/6399-Indiana-3-Region-Classification_v3.pdf#page=1",
    )
    documentation = (
        "Regional rates use each child's provider county, which defaults to the "
        "household county. Unknown counties and Adams County, the existing "
        "Indiana household default, use the mixed schedule. October 2025 "
        "weights the FY2023 and regional schedules by calendar days."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        return monthly_reimbursement(
            person, period, p.full_time, p.special_needs_multiplier
        )

    def formula_2025_10_01(person, period, parameters):
        # The regional schedule starts on October 5, within the monthly period.
        effective_date = date(2025, 10, 5)
        old_days = (effective_date - period.start.date).days
        new_days = period.days - old_days
        old = parameters(period).gov.states["in"].fssa.ccdf.rates
        new = parameters(effective_date).gov.states["in"].fssa.ccdf.rates
        old_rate = monthly_reimbursement(
            person, period, old.full_time, old.special_needs_multiplier
        )
        new_rate = regional_monthly_reimbursement(person, period, new)
        return (old_days * old_rate + new_days * new_rate) / period.days

    def formula_2025_11_01(person, period, parameters):
        rates = parameters(period).gov.states["in"].fssa.ccdf.rates
        return regional_monthly_reimbursement(person, period, rates)


def regional_monthly_reimbursement(person, period, rates):
    provider_county = person("in_ccdf_provider_county", period)
    county = where(
        provider_county == provider_county.possible_values.UNKNOWN,
        person.household("county_str", period.this_year),
        provider_county.decode_to_str(),
    )
    region = select(
        [
            np.isin(county, rates.rate_region.urban),
            np.isin(county, rates.rate_region.rural),
        ],
        ["URBAN", "RURAL"],
        default="MIXED",
    )
    return monthly_reimbursement(
        person,
        period,
        rates.full_time_october_2025[region],
        rates.special_needs_multiplier,
    )


def monthly_reimbursement(person, period, rates, special_needs_multiplier):
    provider_type = person("in_ccdf_provider_type", period)
    ptq_level = person("in_ccdf_ptq_level", period)
    age_group = person("in_ccdf_age_group", period)
    weekly_rate = rates[provider_type][ptq_level][age_group]
    monthly_rate = weekly_rate * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
    return monthly_rate * where(
        person("is_disabled", period.this_year), special_needs_multiplier, 1
    )
