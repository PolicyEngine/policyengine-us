from policyengine_us.model_api import *


class ks_tanf_child_support_retained_by_css(Variable):
    value_type = float
    entity = Person
    label = "Kansas TANF assigned child support retained by Child Support Services"
    documentation = (
        "The portion of child_support_received that Child Support Services "
        "retained this month. Supply zero for support paid directly before "
        "assignment. Without this input, reported support is treated as retained."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/current/keesm6220.htm#6220"

    def formula(person, period, parameters):
        return person("child_support_received", period)
