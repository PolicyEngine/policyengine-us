from policyengine_us.model_api import *


class medicaid_child_buy_in_sibling_attendance(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Texas MBIC sibling regularly attends school or job training"
    documentation = (
        "Report verified attendance for the sibling, including qualifying vocational "
        "training. The default uses full-time student status as a proxy."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-111",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-3500-school-or-job-training-attendance",
    )

    def formula(person, period, parameters):
        return person("is_full_time_student", period.this_year)
