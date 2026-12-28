from policyengine_us.model_api import *


class child_care_subsidies(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "Child care subsidies"
    documentation = (
        "Enter 0 for a family that gets no subsidy. If its state program would "
        "pay something, the model then reads the family as outside the program, "
        "so its provider can charge the full bill. To describe a family in "
        "Colorado's program whose parent fee uses up the payment, enter 0 for "
        "co_child_care_subsidies instead. In a run with several SPM units, "
        "enter the total for every unit, because a unit left out is read as 0."
    )
    unit = USD
    current_law_read = True

    adds = "gov.hhs.ccdf.child_care_subsidy_programs"
