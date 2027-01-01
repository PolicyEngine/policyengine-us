from policyengine_us.model_api import *


class debt_relief(Variable):
    value_type = float
    entity = Person
    label = "Debt relief income"
    unit = USD
    documentation = (
        "Income from discharge of indebtedness included in gross income. "
        "Leave out debt discharged in bankruptcy or while insolvent. The "
        "insolvency exclusion is limited to the amount of insolvency "
        "(IRC 108(a)(1), (a)(3))."
    )
    definition_period = YEAR
