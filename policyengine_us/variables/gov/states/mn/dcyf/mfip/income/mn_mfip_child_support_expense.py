from policyengine_us.model_api import *


class mn_mfip_child_support_expense(Variable):
    value_type = float
    entity = Person
    label = "Court-ordered child support paid in the month for Minnesota MFIP"
    documentation = (
        "Actual payments for children outside the household, including arrears "
        "and excluding employer withholding fees. If omitted, use the monthly "
        "share of annual child support expense."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_001833"

    def formula(person, period, parameters):
        return person("child_support_expense", period)
