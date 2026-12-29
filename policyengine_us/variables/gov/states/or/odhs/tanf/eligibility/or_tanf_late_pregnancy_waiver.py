from policyengine_us.model_api import *


class or_tanf_late_pregnancy_waiver(Variable):
    value_type = bool
    entity = Person
    label = "Oregon TANF late pregnancy waiver"
    documentation = (
        "Whether the late pregnancy requirement is waived this month for "
        "the pregnant person because an applicant is at risk of further "
        "or future domestic violence. Entering it also says that the person "
        "is pregnant this month."
    )
    definition_period = MONTH
    reference = (
        "https://records.sos.state.or.us/ORSOSWebDrawer/Record/8179138/File/document#page=75",
        "https://ch461rules.odhs.oregon.gov/historical/461-135-1200_history.pdf#page=17",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-135-0070",
    )

    def formula(person, period, parameters):
        return False
