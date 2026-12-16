from policyengine_us.model_api import *


class ct_msp_nonapplicant_employment_expenses(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Connecticut MSP allowable employment expenses of the nonapplicant working spouse"
    defined_for = StateCode.CT
    reference = (
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Policy-Transmittals/2014/UP-14-02.pdf#page=2",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/fair-hearings/other-medicaid-eligibility/other-medicaid-eligibility-2024/omel_2024_226828.pdf#page=8",
    )
