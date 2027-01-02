from policyengine_us.model_api import *


class NDCCAPAgeExtension(Enum):
    NOT_STATED = "No confirmed continuation"
    CONTINUING_AT_13 = "Confirmed continuation at age 13"
    BIRTHDAY_MONTH_14 = "Confirmed continuation in the 14th birthday month"


class nd_ccap_age_extension(Variable):
    value_type = Enum
    possible_values = NDCCAPAgeExtension
    default_value = NDCCAPAgeExtension.NOT_STATED
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.ND
    label = "North Dakota CCAP confirmed age continuation"
    documentation = (
        "For a child aged 12 at application or review who turned 13 during "
        "coverage, enter each covered month separately through the month "
        "of the 14th birthday (400-28-35-02)."
    )
    reference = "https://www.nd.gov/dhs/policymanuals/40028/Content/ML/2025/CCAP%20ML%203909%20Effective%20May.1.2025.pdf#page=3"

    def formula(person, period, parameters):
        # Override automatic input carryover for months without confirmation.
        return person.filled_array(NDCCAPAgeExtension.NOT_STATED.index, dtype=np.int8)
