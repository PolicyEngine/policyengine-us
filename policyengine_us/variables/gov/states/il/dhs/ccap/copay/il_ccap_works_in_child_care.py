from policyengine_us.model_api import *


class il_ccap_works_in_child_care(Variable):
    value_type = bool
    entity = Person
    label = "Works in child care for Illinois CCAP"
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=54862"
    documentation = (
        "Under IDHS policy 04.02.01, enter yes for an employee of a licensed "
        "or license-exempt child care center or home, including a licensed "
        "group child care home, who spends at least 75% of their regular "
        "daily work on early childhood education and care. The default no "
        "means not entered."
    )
