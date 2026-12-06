from policyengine_us.model_api import *


class la_fitap_earned_income_disregard_months_used(Variable):
    value_type = int
    entity = Person
    label = "Months of Louisiana FITAP earnings disregard already used"
    unit = "month"
    definition_period = MONTH
    default_value = 0
    reference = "https://www.doa.la.gov/media/oq1j3hys/67.docx"
    documentation = (
        "Enter the lifetime number of months the person received the $900 FITAP "
        "earnings disregard before the month being evaluated. Include months "
        "from earlier certification periods. Update the count as the person "
        "uses the disregard. The default is zero when no history is supplied."
    )
