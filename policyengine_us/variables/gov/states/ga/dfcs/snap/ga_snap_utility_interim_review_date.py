from policyengine_us.model_api import *


class ga_snap_utility_interim_review_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    label = "Date Georgia SNAP most recently reviewed a reported utility change"
    documentation = (
        "Supply the date of a periodic or interim review that updated shelter "
        "expenses after the current SNAP certification."
    )
    defined_for = StateCode.GA
    reference = "https://pamms.dhs.ga.gov/dfcs/snap/3617/#_shelter_expense"
