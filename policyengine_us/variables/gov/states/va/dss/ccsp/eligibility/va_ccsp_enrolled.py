from policyengine_us.model_api import *


class va_ccsp_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is currently enrolled in Virginia Child Care Subsidy Program"
    defined_for = StateCode.VA
    documentation = (
        "Keep family enrollment true during the 12-month certification. "
        "Enter true for the year or for each enrolled month. A blank month "
        "means no enrollment. The family income limit is 85% of state median "
        "income. For each child, enter va_ccsp_child_aged_out_during_certification "
        "for the year or individual months. Enter 0 if already too old at "
        "determination, 1 if the child turned 13 (18 for the special limit) "
        "during certification, or -1 to use that month's family enrollment "
        "in the first year past the limit."
    )
    reference = (
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56",
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=90",
    )

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
