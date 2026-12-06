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
        "needs allowance (including statutory garnished support increases "
        "under Minn. Stat. § 256B.35 subd. 1(c)-(d)) or the improved veterans "
        "pension allowance. Month-scoped (resets to 0 in other months)."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.0575",
        "https://uscode.house.gov/us/usc/t38/s5503/",
    )

    def formula(person, period, parameters):
        # Month-scoped so an improved VA pension input in one month does not
        # carry forward into a later month with a different income mix.
        return 0
