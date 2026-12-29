from policyengine_us.model_api import *


class ALSSP1973NursingProgram(Enum):
    NONE = "No December 1973 Alabama money payment"
    OAP = "Old Age Pension"
    APTD = "Aid to the Permanently and Totally Disabled"
    AB = "Aid to the Blind"


class al_ssp_1973_nursing_program(Variable):
    value_type = Enum
    entity = Person
    label = "Alabama SSP December 1973 money payment program"
    definition_period = MONTH
    defined_for = StateCode.AL
    possible_values = ALSSP1973NursingProgram
    default_value = ALSSP1973NursingProgram.NONE
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=104"
