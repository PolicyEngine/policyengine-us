from policyengine_us.model_api import *


class military_retirement_pay_is_armed_forces(Variable):
    value_type = bool
    entity = Person
    label = "Military retirement pay is from the armed forces"
    definition_period = YEAR
    default_value = True
    documentation = (
        "One flag classifies both a person's own military retirement pay and "
        "their survivor annuity. The armed forces include the Army, Navy, Air "
        "Force, Marine Corps, Space Force and Coast Guard (10 U.S.C. "
        "101(a)(4)). Set the flag to false for retired pay or survivor "
        "annuities from the commissioned corps of the National Oceanic and "
        "Atmospheric Administration or the Public Health Service (10 U.S.C. "
        "101(a)(5)). Some state exclusions cover only the armed forces. A "
        "retiree from either corps who also receives an armed forces Survivor "
        "Benefit Plan annuity cannot classify the two payments separately."
    )
    reference = ("https://uscode.house.gov/us/usc/t10/s101/",)
