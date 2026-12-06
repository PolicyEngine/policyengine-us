from policyengine_us.model_api import *


class hi_medicaid_ltss_determination_day_of_month(Variable):
    value_type = int
    entity = Person
    label = "Hawaii Medicaid LTSS determination day of month"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Optional day of month (1 to 31) for Hawaii intra-month FPL/OCN "
        "standard transitions (such as the January 13, 2026 Med-QUEST update "
        "from $1,500 to $1,530 individual / $2,075 couple). When 0 (default), "
        "evaluates on day 1 of the determination month."
    )
    reference = "https://medquest.hawaii.gov/api/media/file/2026%20PPDO%20MAGI%20and%20MAGI-Excepted%20Income%20Standards%20CHART.pdf#page=2"

    def formula(person, period, parameters):
        return 0
