from policyengine_us.model_api import *


class is_wccc_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Currently enrolled in Washington Working Connections Child Care"
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "Whether the family already gets the subsidy. It selects the income "
        "limit for families who reapply. It doesn't by itself keep the copay "
        "from before October 2026. For that, answer "
        "wa_wccc_authorized_before_october_2026."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0005"
