from policyengine_us.model_api import *


class ut_ccap_approved_weekly_hours(Variable):
    value_type = float
    entity = Person
    label = "Weekly hours of child care need approved by Utah CCAP"
    definition_period = MONTH
    unit = "hour"
    default_value = -1.0
    reference = "https://jobs.utah.gov/Infosource/eligibilitymanual/300_Participation_Requirements/330-3_Determining_Need_for_Child_Care.htm"
    documentation = (
        "Enter the approved weekly need for each benefit month. The default of "
        "-1 indicates that approved need was not supplied."
    )
