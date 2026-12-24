from policyengine_us.model_api import *


class or_tanf_late_pregnancy(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Oregon TANF late pregnancy requirement"
    documentation = (
        "Whether the month is at most one calendar month before the month of "
        "the expected due date, or Oregon waives that requirement."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-135-0070",
        # PDF pages 1-2, 6, 53-54
        "https://ch461rules.odhs.oregon.gov/historical/461-135-0070_history.pdf#page=1",
    )
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf.pregnancy
        due_date = person("or_tanf_pregnancy_due_date", period)
        due_month = due_date.astype("datetime64[M]")
        month = np.datetime64(period.start.date, "M")
        # Without a due date, the default is a date far in the future.
        near_due_month = month >= due_month - np.timedelta64(
            int(p.months_before_due_month), "M"
        )
        waived = (
            person("or_tanf_late_pregnancy_waiver", period)
            & p.domestic_violence_waiver_in_effect
        )
        return near_due_month | waived
