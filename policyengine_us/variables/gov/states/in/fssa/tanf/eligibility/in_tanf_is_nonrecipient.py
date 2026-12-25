from policyengine_us.model_api import *


class in_tanf_is_nonrecipient(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receives no Indiana TANF though in the SPM unit"
    documentation = (
        "For example, a stepparent who declines to participate. The model uses "
        "it only for the minimum grant, which needs a participating "
        "caretaker's earnings. An entry carries forward to later months until "
        "another replaces it. Once one family in a run enters it for a month, the "
        "other families' earlier entries stop carrying forward, so in a run "
        "with several families enter it for every month and every family."
    )
    # PDF pages 21-23
    reference = "https://www.in.gov/fssa/dfr/files/3200.pdf#page=21"
