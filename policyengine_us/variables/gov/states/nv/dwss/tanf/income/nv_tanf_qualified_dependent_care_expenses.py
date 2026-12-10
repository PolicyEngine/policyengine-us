from policyengine_us.model_api import *


class nv_tanf_qualified_dependent_care_expenses(Variable):
    value_type = float
    entity = Person
    label = "Reported monthly Nevada TANF qualifying dependent care expenses"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        # PDF pages 25-26
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=25"
    )
    documentation = (
        "Enter only verified costs for this person's care, net of reimbursement, "
        "necessary for an eligible or sanctioned wage earner's employment and "
        "paid to a provider outside the assistance household. Enter zero for "
        "expenses that fail these conditions. The default estimates the cost "
        "from reported child or adult care expenses."
    )
    default_value = -1
