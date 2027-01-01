from policyengine_us.model_api import *


class ct_ssp_protected_va_pension(Variable):
    value_type = float
    entity = Person
    label = "Protected portion of VA benefits for Connecticut SSP facility residents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    documentation = (
        "Monthly amount of the reduced VA Improved Pension. VA cuts the "
        "Improved Pension to $90 a month for a nursing-facility resident "
        "covered by Medicaid who is a veteran without a dependent spouse or "
        "child, or a surviving spouse without a dependent child. This follows "
        "SSA's description in POMS SI 00830.308; 38 U.S.C. 5503(d) sets the "
        "$90 limit. The cut starts after the month of admission, so enter $0 "
        "for that month and earlier. VA does not make this cut for a veteran "
        "with a dependent spouse or child, or for a surviving spouse with a "
        "dependent child, so enter $0 for them too. "
        "Other VA pensions and compensation do not qualify. Also include the "
        "amount in veterans_benefits, which is annual: $90 a month here is "
        "$1,080 a year there. The model protects no more than $90 a month and "
        "no more than the person's own VA benefits."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t38/s5503/#d",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830308",
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Policy-Transmittals/2011/11-10.pdf#page=2",
        "https://portal.ct.gov/-/media/departments-and-agencies/dss/brochures/long-term-care-waiver-information/w-1659.pdf#page=6",
    )
