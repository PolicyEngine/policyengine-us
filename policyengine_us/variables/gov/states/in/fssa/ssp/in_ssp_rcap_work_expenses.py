from policyengine_us.model_api import *


class in_ssp_rcap_work_expenses(Variable):
    value_type = float
    entity = Person
    label = "Indiana RCAP specified payroll withholding, transportation and mandatory employment expenses"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://codes.findlaw.com/in/title-12-human-services/in-code-sect-12-10-6-2-1/"
    )
    unit = USD
