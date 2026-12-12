from policyengine_us.model_api import *


class ct_msp_va_non_service_connected_or_housebound_pension(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Connecticut MSP VA non-service-connected pension or Housebound benefit included in reported veterans benefits, excluding Aid and Attendance"
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/current/pub/chap_319o.htm#sec_17b-28i"
