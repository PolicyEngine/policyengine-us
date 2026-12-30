from policyengine_us.model_api import *


class ca_state_supplement_waived(Variable):
    value_type = bool
    entity = Person
    label = "California optional state supplement waived"
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415049#b1",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058#b1",
    )
    documentation = "The recipient waived the optional supplement (SSA code Y) separately from federal SSI."
