from policyengine_us.model_api import *


class tn_ecf_choices_worker_spousal_deeming(Variable):
    value_type = bool
    entity = Person
    label = "TennCare deems spouse income for the ECF CHOICES worker SSI test"
    definition_period = MONTH
    defined_for = StateCode.TN
    documentation = (
        "Report a positive spousal deeming determination under rule "
        "1200-13-20-.08(6)(d)5(ii). It changes the SSI federal benefit rate "
        "for the second test only. Supply the associated countable amount in "
        "tn_ecf_choices_worker_ssi_income."
    )
    reference = "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08"

    def formula(person, period, parameters):
        return False
