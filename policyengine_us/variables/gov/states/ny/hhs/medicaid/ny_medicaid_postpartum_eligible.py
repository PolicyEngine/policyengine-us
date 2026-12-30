from policyengine_us.model_api import *


class ny_medicaid_postpartum_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for New York postpartum Medicaid continuation"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/23adm02.pdf#page=2",
    )
    documentation = (
        "Evaluated at the start of the month, including January for annual "
        "Medicaid. The pregnancy end date shared with WIC takes precedence "
        "over the annual count of days postpartum as of January 1."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid
        months = int(p.postpartum_coverage_months)
        year = period.this_year
        established = person("ny_medicaid_eligible_during_pregnancy", year)
        end = person("ri_pregnancy_end_date", year)
        start = np.datetime64(period.start.date)
        # The whole anniversary month is covered, even across a leap day.
        earliest = (start.astype("datetime64[M]") - months).astype("datetime64[D]")
        dated = (end >= earliest) & (end <= start)
        # Compare days directly so the default infinite count needs no cast.
        days = person("count_days_postpartum", year)
        january = np.datetime64(year.start.date)
        by_days = (days >= 0) & (days <= (january - earliest).astype(int))
        in_window = where(end == np.datetime64("1970-01-01"), by_days, dated)
        return established & (months > 0) & in_window
