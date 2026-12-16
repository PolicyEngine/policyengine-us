from policyengine_us.model_api import *


class ct_ssp_protected_va_pension(Variable):
    value_type = float
    entity = Person
    label = "Protected portion of VA benefits for Connecticut SSP facility residents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    documentation = (
        "Report the reduced VA Improved Pension protected for a qualifying "
        "Medicaid nursing-facility resident. Include this amount in "
        "the annual veterans_benefits total as well."
    )
    reference = (
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Policy-Transmittals/2011/11-10.pdf#page=2",
        "https://portal.ct.gov/-/media/departments-and-agencies/dss/brochures/long-term-care-waiver-information/w-1659.pdf#page=6",
    )
