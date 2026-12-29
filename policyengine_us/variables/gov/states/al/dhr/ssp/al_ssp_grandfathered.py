from policyengine_us.model_api import *


class al_ssp_grandfathered(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP grandfathered cohort membership"
    definition_period = MONTH
    defined_for = StateCode.AL
    default_value = False
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=9",
        "https://admincode.legislature.state.al.us/api/rule/660-2-4-.26",
    )
    documentation = (
        "Indicates continued membership in the March 1986 non-SSI home care "
        "or June 1981 cerebral palsy cohort. Clear this flag after a break in "
        "continuing eligibility. For home care on SSI, specify September 1986 "
        "membership (0 for March only, 1 for continuing September care) and "
        "supply the December 1973 program separately for mandatory nursing care."
    )
