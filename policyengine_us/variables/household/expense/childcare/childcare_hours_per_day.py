from policyengine_us.model_api import *


class childcare_hours_per_day(Variable):
    value_type = float
    entity = Person
    label = "Child care hours per day"
    definition_period = YEAR
    unit = "hour"
    documentation = (
        "These are the average hours on a day of care. "
        "Nebraska's child care subsidy treats this as the length of each day "
        "of care in the child's home, so if days differ, omit this entry for "
        "that child and enter childcare_hours_per_week instead."
    )
