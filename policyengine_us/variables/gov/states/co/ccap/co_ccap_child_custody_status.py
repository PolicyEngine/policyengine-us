from policyengine_us.model_api import *


class ChildCustodyStatus(Enum):
    UNSPECIFIED = "Unspecified"
    IN_CUSTODY = "In custody"
    NOT_IN_CUSTODY = "Not in custody"


class co_ccap_child_custody_status(Variable):
    value_type = Enum
    entity = Person
    possible_values = ChildCustodyStatus
    default_value = ChildCustodyStatus.UNSPECIFIED
    label = "Child custody status for Colorado CCAP"
    documentation = (
        "Whether the child lives with or is in the legal custody of the caretaker "
        "when care is requested. Supply the actual custody status when known. "
        "The default uses tax dependency as a proxy."
    )
    reference = (
        # 8 CCR 1403-1 3.103(MM) and 3.111(F), PDF pages 8, 35
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=8",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        return person.filled_array(ChildCustodyStatus.UNSPECIFIED.index, dtype=np.int8)
