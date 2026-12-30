from policyengine_us.model_api import *


class de_ssp_waived(Variable):
    value_type = bool
    entity = Person
    label = "Delaware optional state supplement waived"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415049#c1",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058#c1",
    )
    documentation = "The recipient waived the optional supplement (SSA code Y) separately from federal SSI."
