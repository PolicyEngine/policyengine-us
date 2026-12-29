from policyengine_us.model_api import *


class va_ccsp_child_aged_out_during_certification(Variable):
    value_type = int
    quantity_type = STOCK
    default_value = -1
    entity = Person
    label = "Child reached the Virginia CCSP age limit during certification"
    documentation = (
        "The child was eligible at determination and turned 13, or 18 for "
        "a child subject to the higher limit, during the current 12-month "
        "eligibility period. Enter the year or each applicable month. "
        "Yes (1) continues eligibility and no (0) rules it out even if "
        "the family is enrolled. A blank (-1) uses that month's family "
        "enrollment in the first year past the age limit."
    )
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=79",
    )

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
