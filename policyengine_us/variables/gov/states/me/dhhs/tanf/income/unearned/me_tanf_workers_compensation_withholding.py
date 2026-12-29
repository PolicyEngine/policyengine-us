from policyengine_us.model_api import *


class me_tanf_workers_compensation_withholding(Variable):
    value_type = float
    entity = Person
    label = "Workers' compensation withholding excluded by Maine TANF"
    documentation = (
        "Enter amounts withheld from regular workers' compensation that month "
        "for court-ordered support or alimony, Title IV-D support, or "
        "recoupment by the agency that issued the benefit."
    )
    definition_period = MONTH
    unit = USD
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=7",
    )
