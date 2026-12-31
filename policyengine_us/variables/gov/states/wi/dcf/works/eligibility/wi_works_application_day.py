from policyengine_us.model_api import *


class wi_works_application_day(Variable):
    value_type = int
    entity = SPMUnit
    label = "Day of the month of the Wisconsin Works application"
    documentation = (
        "When omitted or zero, use the guideline adopted in the application month."
    )
    definition_period = MONTH
    reference = "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2403.pdf#page=140"
