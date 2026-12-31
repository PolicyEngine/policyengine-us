from policyengine_us.model_api import *


class me_tanf_workers_compensation_lump_sum(Variable):
    value_type = float
    entity = Person
    label = "Nonrecurring workers' compensation received for Maine TANF"
    documentation = (
        "Report the nonrecurring portion of annual workers_compensation in the "
        "month it was received. Exclude it from other cash assets in that month."
    )
    definition_period = MONTH
    unit = USD
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=108",
    )
