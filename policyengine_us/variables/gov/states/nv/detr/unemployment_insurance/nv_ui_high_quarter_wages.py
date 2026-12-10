from policyengine_us.model_api import *


class nv_ui_high_quarter_wages(Variable):
    """Total wages paid by employers in the quarter of the base period with
    the highest wages. NRS 612.340(1) sets the weekly benefit amount from this
    figure and NRS 612.375(1)(d)(1) compares base period wages with it. The
    base period is the first four of the last five completed calendar quarters
    before the benefit year (NRS 612.025(1)). PolicyEngine cannot derive
    quarterly wages from annual data, so this is a direct input rather than a
    computed value; populate it through test fixtures or a reform. It defaults
    to zero, so the program is inert in microsimulation until supplied.
    """

    value_type = float
    entity = Person
    label = "Nevada UI high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NV
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec340",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375",
    )
