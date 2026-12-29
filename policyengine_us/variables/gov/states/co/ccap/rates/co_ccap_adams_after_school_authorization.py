from policyengine_us.model_api import *


class AdamsAfterSchoolAuthorization(Enum):
    NOT_STATED = "No unit reported"
    PART_TIME = "Part time"
    FULL_TIME = "Full time"
    DISABILITY_PART_TIME = "Part time at the approved disability rate"
    DISABILITY_FULL_TIME = "Full time at the approved disability rate"


class co_ccap_adams_after_school_authorization(Variable):
    value_type = Enum
    possible_values = AdamsAfterSchoolAuthorization
    default_value = AdamsAfterSchoolAuthorization.NOT_STATED
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CO
    label = "Adams County CCCAP after-school authorization for this child"
    documentation = (
        "Enter the approved unit each month for after-school care alone at a "
        "tier 1 or 2 center. Report a disability unit only when the county "
        "approved that rate. Reported hours determine the unit when available."
    )
    reference = (
        "https://drive.google.com/drive/folders/1YSLL5Sn32NyKbp8Z0063ldFbAhQwfHW_"
    )

    def set_input(holder, period, array):
        # A custom handler keeps Core from extending one child's January
        # decision when another child supplies an annual value.
        set_input_dispatch_by_period(holder, period, array)

    def formula(person, period, parameters):
        # A decision for one month must not carry into the next.
        return person.filled_array(
            AdamsAfterSchoolAuthorization.NOT_STATED.index, dtype=np.int8
        )
