from policyengine_us.model_api import *


class co_ccap_business_hours(Variable):
    value_type = float
    entity = Person
    label = "Verified Colorado CCCAP hours in self-employment"
    documentation = (
        "Hours for the business the caretaker is verifying for this month. "
        "Use the same period as the verified profit. Supply zero for a month "
        "without that work. A missing value is represented by -1."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    default_value = -1
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=19"

    def formula(person, period, parameters):
        # Verification applies to the reported month.
        return person.filled_array(-1)
