from policyengine_us.model_api import *


class in_tanf_minimum_grant_disqualified(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Disqualified from the Indiana TANF minimum grant"
    documentation = (
        "Whether a sanction, voluntary quit penalty or fiscal penalty applies, "
        "or the family received no TANF cash in the prior month. The model "
        "otherwise takes an enrolled family to have received cash. An entry "
        "carries forward to later months until another replaces it. Once one "
        "family in a run enters it for a month, the other families' earlier "
        "entries stop carrying forward, so in a run with several families "
        "enter it for every month and every family."
    )
    # PDF pages 41-42
    reference = "https://www.in.gov/fssa/dfr/files/3400.pdf#page=41"
