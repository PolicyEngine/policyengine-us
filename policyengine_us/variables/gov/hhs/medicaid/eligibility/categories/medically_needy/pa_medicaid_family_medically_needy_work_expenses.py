from policyengine_us.model_api import *


class pa_medicaid_family_medically_needy_work_expenses(Variable):
    entity = Person
    value_type = float
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.PA
    label = "Verified Pennsylvania medically needy work and personal expenses"
    documentation = (
        "Report the worker's total verified taxes, mandatory union dues and "
        "allowable travel expenses. The monthly minimum applies automatically. "
        "Do not include these expenses again in additional deductions."
    )
    reference = "http://services.dpw.state.pa.us/oimpolicymanuals/ma/361_MNO_Deductions/361_2_Deductions_TANF_GA_Related.htm"

    def formula(person, period, parameters):
        return 0
