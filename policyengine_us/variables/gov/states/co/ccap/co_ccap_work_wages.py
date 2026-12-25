from policyengine_us.model_api import *


class co_ccap_work_wages(Variable):
    value_type = float
    entity = Person
    label = "Verified Colorado CCCAP gross wages at a job"
    documentation = (
        "Gross wages for the job and pay period used for the verified hours. "
        "Supply wages and hours for a qualifying job if the caretaker has "
        "more than one. Only the activity test reads this amount. Enter the "
        "year's wages as employment_income too, or the income test and the "
        "parent fee leave them out."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    unit = USD
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=19"

    def formula(person, period, parameters):
        # Verification applies to the reported month.
        return person.filled_array(0)
