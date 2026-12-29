from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import claim_start_dates
from policyengine_us.variables.gov.states.ks.dol.unemployment_insurance._benefit_year import (
    LONGEST_BENEFIT_YEAR_DAYS,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_dates,
)


class ks_ui_max_weeks(Variable):
    """Maximum benefit weeks under K.S.A. 44-704(j).

    HB 2196 (2021), section 12, K.S.A. 44-704(j)-(l). Use the benefit
    year's start for the rate and the temporary 26 weeks from January 1,
    2020 through September 4, 2021. A negative start dates a continuing
    claim. Annual data cannot split 2021 payments at September 5, so use
    the temporary rule for covered starts in that pay year. A blank start
    keeps the ordinary limit. Payments in 2022 use the ordinary schedule.
    """

    value_type = int
    entity = Person
    label = "Kansas UI maximum weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html"

    def formula(person, period, parameters):
        days = person("unemployment_insurance_benefit_year_start_day", period)
        dates = claim_start_dates(days, period, LONGEST_BENEFIT_YEAR_DAYS)
        # A benefit year can straddle the end of the temporary payment window.
        ordinary = np.datetime64("2021-09-05")
        pay_year = np.datetime64(period.start.date)
        dates = np.where(days == 0, np.maximum(pay_year, ordinary), dates)
        if pay_year >= ordinary:
            dates = np.maximum(dates, ordinary)

        def weeks_at(tree):
            p = tree.gov.states.ks.dol.unemployment_insurance.duration
            return p.weeks_by_unemployment_rate.calc(p.unemployment_rate)

        return (
            read_at_dates(dates, parameters, weeks_at)
            if dates.size
            else weeks_at(parameters(period))
        )
