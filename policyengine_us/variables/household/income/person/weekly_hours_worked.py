from policyengine_us.model_api import *


class weekly_hours_worked(Variable):
    value_type = float
    entity = Person
    label = "average weekly hours worked"
    unit = "hour"
    documentation = "Hours worked per week on average."
    definition_period = YEAR
    adds = [
        "weekly_hours_worked_before_lsr",
        "weekly_hours_worked_behavioural_response",
    ]


class weekly_hours_worked_before_lsr(Variable):
    value_type = float
    entity = Person
    label = "average weekly hours worked (before labor supply responses)"
    unit = "hour"
    definition_period = YEAR
    documentation = (
        "Usual weekly hours worked, before labor supply responses. Datasets "
        "populate this from survey data as usual hours in the weeks worked; "
        "the SNAP ABAWD (20-hour) and general (30-hour) work-requirement "
        "tests read it through snap_work_requirement_weekly_hours, which "
        "averages it over weeks worked. The "
        "default is 0, not a full-time 40, so a household or dataset that "
        "fails to populate it reads as 'no hours' and fails the work-hours "
        "test loudly, rather than silently clearing every hours-conditioned "
        "work requirement — the failure mode where a missing or degenerate "
        "hours column makes work-requirement reforms a no-op."
    )
    default_value = 0
