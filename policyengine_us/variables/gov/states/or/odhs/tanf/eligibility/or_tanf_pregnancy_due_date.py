from policyengine_us.model_api import *


class or_tanf_pregnancy_due_date(Variable):
    value_type = date
    default_value = date.max
    entity = Person
    label = "Expected due date for Oregon TANF"
    documentation = (
        "Enter the expected due date in each month the person is pregnant. "
        "A date also says that the person is pregnant that month. Leave it "
        "blank in months after the pregnancy ends. An entered date takes "
        "precedence over the pregnancy month. Without a date, enter "
        "is_pregnant and current_pregnancy_month, resetting the month to "
        "zero after pregnancy ends."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-135-0070"
    )

    def formula(person, period, parameters):
        # Each month's due date also records that the pregnancy is ongoing.
        return date.max
