from policyengine_us.model_api import *


class ms_wd_work_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi Working Disabled work eligible"
    definition_period = MONTH
    reference = (
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=31",
        "https://medicaid.ms.gov/medicaid-coverage/who-qualifies-for-coverage/working-disabled/",
    )
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dom.wd.eligibility.work
        # DOM §400.06 tests paid activity in the month. Keep the original
        # annual proxy where there is no monthly report.
        if has_input_for_period(
            person.simulation, "medicaid_worker_buy_in_hours", period
        ):
            hours = person("medicaid_worker_buy_in_hours", period)
        else:
            hours = person("monthly_hours_worked", period.this_year)
        return hours >= p.monthly_hours
