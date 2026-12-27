from policyengine_us.model_api import *


class railroad_benefits_lump_sum_received(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Railroad Retirement lump sum received this month"
    documentation = (
        "Report the month and amount of a one-time railroad payment for "
        "Wisconsin Shares. Include these dollars in the corresponding annual "
        "railroad lump sum and annual gross benefits. Wisconsin Shares counts "
        "no lump sum without a month."
    )
    calculate_output = calculate_output_add
    reference = "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=63"
