from policyengine_us.model_api import *


class mt_tanf_continuous_presence_until_qualified(Variable):
    value_type = bool
    entity = Person
    label = "Continuous U.S. presence until qualification for Montana TANF"
    documentation = (
        "Whether the person was continuously present from the last entry "
        "before August 22, 1996, until obtaining qualified status."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-1997-11-17/pdf/97-29851.pdf#page=72"
    )
