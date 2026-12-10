from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dua.unemployment_insurance.ma_ui_benefit_year_start_day import (
    ma_ui_start_dates,
)


class ma_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Massachusetts UI maximum number of weeks of regular benefits"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section1",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section30",
        "https://www.mass.gov/doc/dua-advisory-council-meeting-minutes-may-2025/download#page=2",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.ma.dua.unemployment_insurance.duration
        start = ma_ui_start_dates(person, period)
        end = start + np.timedelta64(p.benefit_year_weeks, "W")
        # The underlying dated parameter avoids creating a full parameter
        # snapshot for every rate change within the benefit year.
        policy = person.simulation.tax_benefit_system.parameters
        duration = policy.gov.states.ma.dua.unemployment_insurance.duration
        rates = duration.highest_metro_unemployment_rate.values_list
        low_at_filing = np.zeros_like(start, dtype=bool)
        high_in_benefit_year = np.zeros_like(start, dtype=bool)
        next_date = np.datetime64("9999-12-31")
        for rate in rates:
            date = np.datetime64(rate.instant_str)
            if rate.value is not None:
                if rate.value <= p.low_unemployment_rate_threshold:
                    low_at_filing |= (date <= start) & (start < next_date)
                else:
                    high_in_benefit_year |= (date < end) & (start < next_date)
            next_date = date
        return where(
            low_at_filing & ~high_in_benefit_year,
            p.low_unemployment_weeks,
            p.ordinary_weeks,
        )
