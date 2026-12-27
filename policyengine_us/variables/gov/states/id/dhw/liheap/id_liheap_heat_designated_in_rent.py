from policyengine_us.model_api import *


class id_liheap_heat_designated_in_rent(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Pays heat as a designated portion of rent for Idaho LIHEAP"
    documentation = (
        "Whether the household's rent includes heat as a designated portion, so "
        "that the household incurs its heating costs through rent. Applies only "
        "when heat_expense_included_in_rent is true. Heat included in rent "
        "without a designated portion is not a specific heating-cost obligation."
    )
    definition_period = YEAR
    defined_for = StateCode.ID
    default_value = False
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=5",
        "https://liheapch.acf.gov/docs/2027/state-plans/ID_Plan_2027.pdf#page=9",
    )
