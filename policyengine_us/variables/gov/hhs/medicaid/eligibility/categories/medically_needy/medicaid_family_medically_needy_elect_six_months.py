from policyengine_us.model_api import *


class medicaid_family_medically_needy_elect_six_months(Variable):
    entity = Person
    value_type = bool
    label = "Applicant elects a six-month family spenddown when optional"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.gc.nh.gov/rules/state_agencies/he-w800.html",
    )
    documentation = (
        "Report an approved election. In New Hampshire, switching an open "
        "one-month case to six months requires reapplication. The model "
        "treats each month's projected income and limits as known when "
        "the six-month case opens under He-W 878.01(k)(1)."
    )
