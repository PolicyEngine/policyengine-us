from policyengine_us.model_api import *


class nv_ui_base_period_wages(Variable):
    """Total wages paid by employers during the base period, the first four of
    the last five completed calendar quarters before the benefit year
    (NRS 612.025(1)). NRS 612.375(1)(d) uses it for monetary eligibility and
    NRS 612.355(1)(b) caps total benefits at one-third of it. PolicyEngine
    cannot derive quarterly wages from annual data, so this is a direct input
    rather than a computed value; populate it through test fixtures or a
    reform. It defaults to zero, so the program is inert in microsimulation
    until supplied.
    """

    value_type = float
    entity = Person
    label = "Nevada UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NV
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec025",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec355",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375",
    )
