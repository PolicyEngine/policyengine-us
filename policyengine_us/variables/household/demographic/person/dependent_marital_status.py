from policyengine_us.model_api import *


class DependentMaritalStatus(Enum):
    UNSPECIFIED = "Unspecified"
    MARRIED = "Married, including informally separated"
    UNMARRIED = "Unmarried, including legally separated under a decree"


class dependent_marital_status(Variable):
    value_type = Enum
    possible_values = DependentMaritalStatus
    default_value = DependentMaritalStatus.UNSPECIFIED
    entity = Person
    definition_period = YEAR
    label = "Dependent's legal marital status for federal tax purposes"
    reference = "https://uscode.house.gov/us/usc/t26/s7703/"
    documentation = (
        "Status under IRC 7703 for the dependent's own return. Report living "
        "apart separately. If omitted, retain the marital unit and separation "
        "inference for existing households."
    )
