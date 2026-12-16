from policyengine_us.model_api import *


class ma_eaedc_income_counted_for_dta_cash_assistance(Variable):
    value_type = float
    entity = Person
    label = "Income already counted for Massachusetts DTA cash assistance"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MA
    documentation = (
        "Report the portion of this person's income after work expenses that "
        "DTA already counts for their current cash assistance eligibility."
    )
    reference = "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/Inc_Deemed.htm"
