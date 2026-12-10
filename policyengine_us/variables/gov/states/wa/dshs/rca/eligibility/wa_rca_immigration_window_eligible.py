from policyengine_us.model_api import *


class wa_rca_immigration_window_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Washington RCA immigration and ORR-window eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-J/section-400.211",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-J/section-400.220",
        "https://lawfilesext.leg.wa.gov/law/wsr/2025/08/25-08-068.htm",
    )

    def formula(person, period, parameters):
        immigration_eligible = person("wa_rca_immigration_status_eligible", period)
        benefit_date = np.datetime64(period.start.date)
        eligibility_date = person("wa_rca_orr_eligibility_date", ETERNITY)
        has_exact_date = eligibility_date != np.datetime64(date.min)
        elapsed_years = person("years_since_us_entry", period.this_year)
        elapsed_days = np.rint(elapsed_years * 365.25).astype("timedelta64[D]")
        cohort_date = where(
            has_exact_date, eligibility_date, benefit_date - elapsed_days
        )

        # The federal notices set each person's window by ORR eligibility date.
        window = parameters.gov.hhs.orr.refugee_assistance_window_years
        cohorts = window.values_list[::-1]
        cohort_starts = np.array(
            [row.instant_str for row in cohorts], dtype="datetime64[D]"
        )
        cohort_index = np.searchsorted(cohort_starts, cohort_date, side="right") - 1
        window_years = np.array([row.value for row in cohorts], dtype=float)[
            max_(cohort_index, 0)
        ]

        # Use the calendar-month method permitted by 45 CFR 400.220 and
        # illustrated in Washington's earlier rule, WSR 25-08-068.
        elapsed_months = (
            benefit_date.astype("datetime64[M]") - cohort_date.astype("datetime64[M]")
        ).astype(int)
        window_months = np.rint(window_years * 12)
        # Keep the elapsed-years comparison for whole-year windows when a
        # legacy caller supplies only a fractional-years input.
        use_calendar_months = has_exact_date | (window_months % 12 != 0)
        within_window = where(
            use_calendar_months,
            (elapsed_months >= 0) & (elapsed_months < window_months),
            (elapsed_years >= 0) & (elapsed_years < window_years),
        )
        return immigration_eligible & within_window
