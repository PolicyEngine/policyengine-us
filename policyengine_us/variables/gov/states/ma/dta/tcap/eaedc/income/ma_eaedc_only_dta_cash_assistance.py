from policyengine_us.model_api import *


class ma_eaedc_only_dta_cash_assistance(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts DTA cash assistance is this person's only income"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/Inc_Deemed.htm"
