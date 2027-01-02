from policyengine_us.model_api import *


class childcare_hours_per_day(Variable):
    value_type = float
    entity = Person
    label = "Child care hours per day"
    definition_period = YEAR
    unit = "hour"
    documentation = (
        "These are the average hours on a day of care. "
        "For unequal or staggered shifts in Nebraska in-home care, enter the "
        "provider’s total weekly hours across all children in childcare_hours_per_week "
        "on one child, counting overlaps once. Leave that child’s childcare_hours_per_day "
        "and childcare_days_per_week blank. The model cannot infer missing shifts. "
        "For shifts starting together, 11, 1, 1, 1 and 1 hours alongside five "
        "eight-hour days give 11 + 4 × 8 = 43 provider hours. With no fee and a "
        "$40,000 bill, that pays (40 + 3 × 1.5) × 52 × $13.50 = $31,239 in 2025."
    )
