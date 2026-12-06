from policyengine_us.model_api import *


class mn_medicaid_ltss_improved_va_pension(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Medicaid LTSS improved veterans pension income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly improved veterans pension income received by a single "
        "Minnesota institutional resident with no spouse or dependent child. "
        "In a facility not subject to the 38 U.S.C. § 5503(d) $90 nursing "
        "facility reduction (such as an ICF/IID), Minn. Stat. § 256B.0575 "
        "subd. 1(a)(1) allows deducting the greater of the standard personal "
        "needs allowance or the improved veterans pension allowance."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.0575",
        "https://uscode.house.gov/us/usc/t38/s5503/",
    )
