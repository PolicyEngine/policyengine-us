from policyengine_us.model_api import *


class ut_ccap_reported_weekly_care_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    default_value = -1
    label = "Utah CCAP approved weekly care hours for the month"
    documentation = "Use -1 when no monthly schedule is reported."
    reference = "https://jobs.utah.gov/Infosource/eligibilitymanual/300_Participation_Requirements/330-3_Determining_Need_for_Child_Care.htm"

    def formula(person, period, parameters):
        # An unreported month uses the annual schedule.
        return -1
