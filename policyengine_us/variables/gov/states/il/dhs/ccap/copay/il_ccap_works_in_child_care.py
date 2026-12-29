from policyengine_us.model_api import *


class il_ccap_works_in_child_care(Variable):
    value_type = bool
    entity = Person
    label = "Works in child care for Illinois CCAP"
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=54862",
        # 23 Ill. Adm. Code 2060.310(b)
        "https://www.ilga.gov/agencies/JCAR/EntirePart?titlepart=02302060",
    )
    documentation = (
        "Under IDHS policy 04.02.01, enter yes for a parent or guardian of "
        "the child in care who is an employee of a licensed or "
        "license-exempt child care center or home, including a licensed "
        "group child care home, and who spends at least 75% of their regular "
        "daily work on early childhood education and care. Leave it out for "
        "any other adult in the home, whose work doesn't lower the "
        "copayment. The default no means not entered."
    )
