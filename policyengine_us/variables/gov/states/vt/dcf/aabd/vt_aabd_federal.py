from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.aabd._vt_aabd_supplement import (
    vt_aabd_supplement,
)


class vt_aabd_federal(Variable):
    value_type = float
    entity = Person
    label = "Vermont federally administered AABD supplement"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.VT
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0501415058#m2"

    def formula(person, period, parameters):
        return vt_aabd_supplement(person, period, parameters, state_administered=False)
