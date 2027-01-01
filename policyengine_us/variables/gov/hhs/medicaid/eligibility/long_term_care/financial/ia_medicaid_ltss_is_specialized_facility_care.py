from policyengine_us.model_api import *


class ia_medicaid_ltss_is_specialized_facility_care(Variable):
    value_type = bool
    entity = Person
    label = "Iowa resident in specialized nursing-facility, PMIC, or state MHI care"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that an Iowa institutional Medicaid applicant resides in "
        "specialized nursing-facility care (such as a special population or "
        "hospital-based skilled nursing facility), a psychiatric medical "
        "institution for children (PMIC), or a state mental health institute "
        "(MHI). Under Iowa Code § 633C.3(3) and Iowa HHS Employees' Manual "
        "Title 8, Chapter I (printed p. 47 / PDF p. 18), these facilities "
        "carry distinct statutory MAIT ceilings "
        "rather than the ordinary 125% nursing-facility rate, so the ordinary "
        "nursing-facility screen fails closed as UNMODELED when True. "
        "Defaults to False."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/2026/633C.3.pdf",
        "https://hhs.iowa.gov/media/18990/download#page=18",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
