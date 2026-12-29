from policyengine_us.model_api import *


class va_ccsp_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Whether the family is currently enrolled in Virginia Child Care Subsidy Program"
    defined_for = StateCode.VA
    documentation = (
        "Enter true for the year or each month of a running 12-month "
        "certification. A blank month means no enrollment. Enter no for "
        "a child who was already over the age limit at determination. "
        "Only the 85% state median income limit applies because Virginia "
        "assesses age and school status on the application date."
    )
    reference = (
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56",
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=90",
    )

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
