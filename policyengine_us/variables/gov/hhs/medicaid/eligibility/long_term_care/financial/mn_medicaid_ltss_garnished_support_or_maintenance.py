from policyengine_us.model_api import *


class mn_medicaid_ltss_garnished_support_or_maintenance(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Medicaid LTSS garnished child support or divorce maintenance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly court-ordered garnished child support or spousal/divorce "
        "maintenance deducted from countable income under Minn. Stat. "
        "§ 256B.35 and MN DHS EPM § 2.4.2.5.1 in Minnesota's institutional "
        "LTC income calculation."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.35",
        "https://hcopub.dhs.state.mn.us/epm/2_4_2_5_1.htm",
    )

    def formula(person, period, parameters):
        # Formula prevents a one-month input from carrying into later months.
        return 0
