from policyengine_us.model_api import *


class mn_ui_max_weeks(Variable):
    """Maximum payable weeks within the benefit year, excluding the nonpayable week."""

    value_type = int
    entity = Person
    label = "Minnesota UI maximum payable weeks in a benefit year"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/268.035#stat.268.035.6",
        "https://www.revisor.mn.gov/statutes/2026/cite/268.085#stat.268.085.1",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.mn.deed.unemployment_insurance.duration
        month_day = person("mn_ui_benefit_account_effective_date", period) % 10_000
        starts_quarter = np.isin(month_day, (101, 401, 701, 1001))
        benefit_year_weeks = where(
            starts_quarter,
            p.quarter_start_benefit_year_weeks,
            p.standard_benefit_year_weeks,
        )
        return benefit_year_weeks - p.waiting_weeks
