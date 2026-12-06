from policyengine_us.model_api import *


class mn_medicaid_ltss_garnished_child_support(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Medicaid LTSS garnished child support"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly income garnished for child support under a court order in "
        "Minnesota's institutional LTC income calculation. Under Minn. Stat. "
        "§ 256B.35, subd. 1(c), the PNA increase for garnished child support "
        "is capped at $250 per month and applies only to the extent the "
        "garnished amount is not already deducted as a monthly child "
        "allowance under Minn. Stat. § 256B.0575, subd. 1(a)(5)."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.35#stat.256B.35.1",
        "https://hcopub.dhs.state.mn.us/epm/2_4_2_5_1.htm",
    )

    def formula(person, period, parameters):
        return 0
