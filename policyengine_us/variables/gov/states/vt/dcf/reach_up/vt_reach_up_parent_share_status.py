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
        "disregard. An entry for a year holds for each month. An entry for one "
        "month counts for that month only, unless the same family also has an "
        "entry for the year: then it holds to the end of the year."
    )
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = (
        # Rule 2242(b) and Rule 2250.2(a).
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=69",
    )

    # Read each month's entry without carrying it on to later months.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
