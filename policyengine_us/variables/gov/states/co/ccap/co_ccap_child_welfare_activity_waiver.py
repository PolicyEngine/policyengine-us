from policyengine_us.model_api import *


class co_ccap_child_welfare_activity_waiver(Variable):
    value_type = bool
    entity = Person
    label = "Child has a Colorado CCCAP child welfare activity waiver"
    documentation = (
        "The child has a county protective-services placement with an open "
        "child welfare case, or the county has approved Child Welfare Child "
        "Care for this month."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    # PDF pages 37-39
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=37"

    def formula(person, period, parameters):
        # Verification applies to the reported month.
        return person.filled_array(False)
