from policyengine_us.model_api import *


class part_d_lis_pre_application_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Unearned income before the Extra Help application month"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Amount of otherwise included income received before the applicant's "
        "application month. Include income of a spouse living with the applicant "
        "for the same period."
    )
    reference = "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3340"
