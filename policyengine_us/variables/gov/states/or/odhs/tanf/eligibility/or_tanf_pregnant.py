from policyengine_us.model_api import *


class or_tanf_pregnant(Variable):
    value_type = bool
    entity = Person
    label = "Pregnant for Oregon TANF"
    documentation = (
        "Whether the person is pregnant this year, or has a due date or a late "
        "pregnancy waiver entered for this month."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-135-0070"
    )
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        due_date = person("or_tanf_pregnancy_due_date", period)
        return (
            person("is_pregnant", period.this_year)
            | (due_date != np.datetime64(date.max))
            | person("or_tanf_late_pregnancy_waiver", period)
        )
