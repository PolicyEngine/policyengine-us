from policyengine_us.model_api import *


class wa_rca_immigration_window_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Washington RCA immigration and ORR-window eligible"
    documentation = (
        "Monthly approximation of WAC 388-466-0120(5), (8)(a)-(b) and "
        "45 CFR 400.220(b). The first day of the benefit month must fall "
        "on or after the ORR eligibility date and before that date plus "
        "the cohort's limit in months. If the date is missing, estimate it "
        "by subtracting years_since_us_entry from January 1 of the benefit year."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-J/section-400.211",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-J/section-400.220",
    )

    def formula(person, period, parameters):
        immigration_eligible = person("wa_rca_immigration_status_eligible", period)
        eligibility_date = person("orr_eligibility_date", period)
        year_start = np.datetime64(period.this_year.start.date)
        elapsed_years = person("years_since_us_entry", period.this_year)
        elapsed_days = np.rint(elapsed_years * 365.25).astype("timedelta64[D]")
        cohort_date = where(
            eligibility_date != np.datetime64(date.min),
            eligibility_date,
            year_start - elapsed_days,
        )

        # The federal notices set each person's window by ORR eligibility date.
        window = parameters.gov.hhs.orr.refugee_assistance_window_months
        cohorts = window.values_list[::-1]
        cohort_starts = np.array(
            [row.instant_str for row in cohorts], dtype="datetime64[D]"
        )
        cohort_index = np.searchsorted(cohort_starts, cohort_date, side="right") - 1
        window_months = np.array([row.value for row in cohorts])[max_(cohort_index, 0)]

        # Count N first days starting with the first one on or after eligibility.
        # This also works for dates like December 31 when April has no 31st.
        cohort_month = cohort_date.astype("datetime64[M]")
        first_month = cohort_month + (cohort_date > cohort_month).astype(int)
        benefit_month = np.datetime64(period.start.date, "M")
        elapsed_months = (benefit_month - first_month).astype(int)
        return (
            immigration_eligible
            & (elapsed_months >= 0)
            & (elapsed_months < window_months)
        )
