from policyengine_us.model_api import *


class medicaid_postpartum_last_month(Variable):
    value_type = int
    entity = Person
    label = "Last protected Medicaid postpartum month in the assessment year"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_5",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=3",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=18",
    )
    documentation = "Zero denotes no remaining protection. Use a dated end of pregnancy or days elapsed on January 1. A coarse survey indicator retains the existing January day-count proxy. Assess the state election in force at the January determination."

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        days = person("count_days_postpartum", period)
        first = np.datetime64(period.start.date, "D")
        # Avoid casting infinity, the default when no prior pregnancy is known.
        valid = (days >= 0) & (
            days <= (period.start.date - period.last_year.start.date).days
        )
        ended = first - where(valid, days, 0).astype("timedelta64[D]")
        if has_input_for_period(
            person.simulation, "medicaid_pregnancy_end_date", period
        ):
            reported = person("medicaid_pregnancy_end_date", period).astype(
                "datetime64[D]"
            )
            # Core stores 1970-01-01 for missing date entries in mixed arrays.
            dated = reported != np.datetime64("1970-01-01")
            ended = np.where(dated, reported, ended)
            valid = np.where(dated, reported <= first, valid)
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.pregnant
        limit = p.postpartum_coverage[state]
        # Both periods include the day on which pregnancy ends. Only
        # the first of a month has an anniversary minus one day in the
        # preceding month. Month arithmetic also covers a leap year.
        month = ended.astype("datetime64[M]")
        anniversary = (
            month
            + MONTHS_IN_YEAR
            - (ended == month.astype("datetime64[D]")).astype(int)
        )
        minimum = (ended + (limit - 1).astype("timedelta64[D]")).astype("datetime64[M]")
        last = np.where(limit == 365, anniversary, minimum)
        remaining = (last - first.astype("datetime64[M]")).astype(int) + 1
        return where(valid, np.clip(remaining, 0, MONTHS_IN_YEAR), 0)
