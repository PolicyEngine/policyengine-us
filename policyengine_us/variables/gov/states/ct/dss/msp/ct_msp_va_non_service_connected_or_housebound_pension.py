from policyengine_us.model_api import *


class ct_msp_va_non_service_connected_or_housebound_pension(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Connecticut MSP VA non-service-connected or Housebound pension included in reported veterans benefits, excluding any Aid and Attendance or Housebound allowance"
    documentation = (
        "Report the Aid and Attendance or Housebound allowance itself in "
        "medicaid_ltss_va_aid_and_attendance_income, not here. That shared "
        "input holds the Housebound allowance as well as Aid and Attendance, "
        "so Connecticut excludes a Housebound allowance from July 2012, "
        "although C.G.S. 17b-28i named only Aid and Attendance pension "
        "benefits until Public Act 25-95 took effect on July 1, 2025."
    )
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_319o.htm#sec_17b-28i",
        "https://www.cga.ct.gov/2025/ACT/PA/PDF/2025PA-00095-R00HB-06438-PA.PDF#page=4",
    )
