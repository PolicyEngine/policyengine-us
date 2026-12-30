from policyengine_us.model_api import *


class la_act_421_cmo_monthly_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.LA
    default_value = -1
    unit = USD
    label = "Louisiana Act 421 child's countable monthly income at assessment"
    documentation = (
        "Enter the verified monthly amount for the child alone under the "
        "institutional budget at the annual determination. A negative "
        "amount means the budget has not been supplied."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2331",
        "https://www.medicaid.gov/medicaid/spa/downloads/LA-23-0002.pdf#page=34",
    )
