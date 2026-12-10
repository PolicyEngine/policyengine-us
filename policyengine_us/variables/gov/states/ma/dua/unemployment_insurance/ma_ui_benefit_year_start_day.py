from policyengine_us.model_api import *


class ma_ui_benefit_year_start_day(Variable):
    """Direct input PolicyEngine cannot derive from annual data. Supply the
    ordinal day of the effective benefit-year start within the modeled year
    (January 1 is day 1). Zero uses January 1 as the annual default.
    """

    value_type = int
    entity = Person
    label = "Massachusetts UI day of the year the benefit year starts"
    unit = "day"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section1",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter151A/Section29",
    )


def ma_ui_start_dates(person, period):
    """Return a calendar date for each claimant's effective start day."""
    first = np.datetime64(str(period.start), "D")
    last = np.datetime64(str(period.stop), "D")
    last_offset = (last - first).astype(int)
    day = person("ma_ui_benefit_year_start_day", period)
    return first + clip(day - 1, 0, last_offset).astype("timedelta64[D]")


def ma_ui_claim_dates(person, period):
    """Yield the person mask and ISO date for each benefit-year start."""
    dates = ma_ui_start_dates(person, period)
    for date in np.unique(dates):
        yield dates == date, str(date)
