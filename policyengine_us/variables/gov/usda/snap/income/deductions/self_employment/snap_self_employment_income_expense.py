from policyengine_us.model_api import *


class snap_self_employment_income_expense(Variable):
    value_type = float
    entity = SPMUnit
    label = "Household business costs allowable against gross receipts for SNAP"
    documentation = (
        "Enter SNAP-allowable costs for the whole household. These can differ "
        "from tax deductions. When entering net profit, also supply each "
        "earner's gross receipts or matching tax expenses so SNAP starts "
        "from income before costs. Enter both tax costs and SNAP costs "
        "because leaving this field blank means SNAP deducts no costs "
        "unless the state allows a percentage of gross receipts."
    )
    unit = USD
    definition_period = YEAR


# Each state defines deductible self-employment income expenses for SNAP.
# E.g. see Mississippi: https://www.law.cornell.edu/regulations/mississippi/18-Miss-Code-R-SS-14-20-4
# The relevant expenses are often linked to TANF self-employment income expenses.
