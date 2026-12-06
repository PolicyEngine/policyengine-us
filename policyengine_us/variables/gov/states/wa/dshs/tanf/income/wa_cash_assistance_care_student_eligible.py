from policyengine_us.model_api import *


class wa_cash_assistance_care_student_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Washington cash assistance age and school requirements as a student"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-404-0005&pdf=true#page=1"
    )
    documentation = (
        "Whether the recipient meets the applying program's age and education "
        "requirements for the month. For TANF, this includes being under 19 and "
        "participating full-time in secondary school or equivalent training "
        "with satisfactory attendance and progress before completion. SFA also "
        "has pathways for people under 21 in qualifying education or special education."
    )
