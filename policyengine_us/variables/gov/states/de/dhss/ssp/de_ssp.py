from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    federal_supplement_payment,
)
from policyengine_us.variables.gov.states.de.dhss.ssp.de_ssp_eligible import (
    _de_ssp_before_waiver,
)


class de_ssp(Variable):
    value_type = float
    entity = Person
    label = "Delaware State Supplementary Payment"
    unit = USD
    definition_period = MONTH
    defined_for = "de_ssp_eligible"
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415008PHI",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-2025.htm",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502001005",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502001010",
    )

    def formula(person, period, parameters):
        eligible = person("de_ssp_eligible", period)
        payment = _de_ssp_before_waiver(person, period, parameters, eligible)
        # Round only after splitting a couple's payment. Code Y is a
        # separate waiver, including when income leaves a state-only award.
        waived = person("de_ssp_waived", period)
        return ~waived * federal_supplement_payment(payment, parameters, period)
