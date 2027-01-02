from policyengine_us.model_api import *


class co_ccap_business_profit(Variable):
    value_type = float
    entity = Person
    label = "Verified Colorado CCCAP self-employment profit"
    documentation = (
        "Gross receipts less CCCAP-allowable verified expenses for the hours "
        "reported. For nonfarm businesses, exclude equipment depreciation "
        "from expenses. Supply profit and hours for a qualifying business if "
        "the caretaker has more than one. Only the activity test reads this "
        "amount. Enter the year's earnings as self_employment_income or "
        "another yearly business income too, or the income test and the "
        "parent fee leave them out."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    unit = USD
    # PDF pages 19, 24-25
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=19"

    def formula(person, period, parameters):
        # Verification applies to the reported month.
        return person.filled_array(0)
