from policyengine_us.model_api import *


class ct_msp_va_aid_and_attendance(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = (
        "Connecticut MSP VA Aid and Attendance included in reported veterans benefits"
    )
    defined_for = StateCode.CT
    reference = "https://www.cga.ct.gov/current/pub/chap_319o.htm#sec_17b-28i"
