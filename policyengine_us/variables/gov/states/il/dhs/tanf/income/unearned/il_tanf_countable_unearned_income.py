from policyengine_us.model_api import *


class il_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15864",
        "https://www.dhs.state.il.us/page.aspx?item=15294",
    )

    adds = ["il_tanf_gross_unearned_income"]
