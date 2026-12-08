from policyengine_us.model_api import *


class ia_medicaid_ltss_is_icf_iid(Variable):
    value_type = bool
    entity = Person
    label = "Iowa Medicaid LTSS applicant resides in or meets LOC for ICF/IID"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that an Iowa institutional Medicaid LTSS applicant meets "
        "intermediate care facility for persons with an intellectual "
        "disability (ICF/IID) level-of-care criteria, which uses a separate "
        "Medical Assistance Income Trust (MAIT) income ceiling under Iowa "
        "Code § 633C.3(3)(a) rather than 125% of the statewide average "
        "nursing facility cost. Fails closed as UNMODELED. Defaults to "
        "False each month."
    )
    reference = "https://www.legis.iowa.gov/docs/code/633C.3.pdf"

    def formula(person, period, parameters):
        # A formula stops a one-month facility flag from carrying into later months.
        return False
