from policyengine_us.model_api import *


class nv_ui_quarters_with_wages(Variable):
    """Number of the four base period quarters in which employers paid the
    person wages, used in the alternative monetary eligibility test of
    NRS 612.375(1)(d)(2). PolicyEngine cannot derive quarterly wages from
    annual data, so this is a direct input rather than a computed value;
    populate it through test fixtures or a reform. It defaults to zero, so the
    program is inert in microsimulation until supplied.
    """

    value_type = int
    entity = Person
    label = "Nevada UI base period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NV
    reference = "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375"
