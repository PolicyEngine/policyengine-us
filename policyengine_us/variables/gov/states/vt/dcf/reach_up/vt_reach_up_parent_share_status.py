from policyengine_core.holders.helpers import get_input_branch, get_stored_input

from policyengine_us.model_api import *


class VTReachUpParentShareStatus(Enum):
    NOT_STATED = "Not stated"
    RECEIVES = "Receives a parent share"
    DOES_NOT_RECEIVE = "Doesn't receive a parent share"


class vt_reach_up_parent_share_status(Variable):
    value_type = Enum
    possible_values = VTReachUpParentShareStatus
    default_value = VTReachUpParentShareStatus.NOT_STATED
    entity = SPMUnit
    label = "Vermont Reach Up parent share in the month"
    documentation = (
        "Whether the state pays the family a parent share in the month, the part "
        "above the disregard of the child support it collects. If not stated, "
        "the program compares a twelfth of the year's child support with the "
        "disregard. A stated month overrides the family's yearly answer for "
        "that month alone. Neither entry changes the amount of support."
    )
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = (
        # Rule 2242(b) and Rule 2250.2(a).
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=69",
    )

    def set_input(holder, period, array):
        # Start each month from the original year, never the preceding month.
        yearly = holder._to_array(array)
        branch = get_input_branch(holder)
        for month in period.get_subperiods(MONTH):
            monthly = get_stored_input(holder, month, branch)
            answer = yearly.copy()
            if monthly is not None:
                stated = monthly != VTReachUpParentShareStatus.NOT_STATED
                answer[stated] = monthly[stated]
            holder._set(month, answer, branch)

    # Read the requested month without carrying a previous answer forward.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
