from policyengine_us.model_api import *


class ct_ssp_protected_va_pension(Variable):
    value_type = float
    entity = Person
    label = "Protected portion of VA benefits for Connecticut SSP facility residents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    documentation = (
        "Monthly amount of the pension that VA reduces to $90 for a "
        "nursing-facility resident covered by Medicaid: a veteran without a "
        "spouse or child, or a surviving spouse without a child (38 U.S.C. "
        "§ 5503(d)). Other VA pensions and compensation do not qualify. "
        "Include the same amount in the annual veterans_benefits total. The "
        "model protects no more than $90 a month and no more than the "
        "person's own VA benefits."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t38/s5503/#d",
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Policy-Transmittals/2011/11-10.pdf#page=2",
        "https://portal.ct.gov/-/media/departments-and-agencies/dss/brochures/long-term-care-waiver-information/w-1659.pdf#page=6",
    )
