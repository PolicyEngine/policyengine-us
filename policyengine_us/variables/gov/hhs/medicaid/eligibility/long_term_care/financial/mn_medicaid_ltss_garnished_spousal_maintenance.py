from policyengine_us.model_api import *


class mn_medicaid_ltss_garnished_spousal_maintenance(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Medicaid LTSS garnished spousal maintenance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly income garnished for spousal/divorce maintenance under a "
        "judgment and decree for dissolution of marriage (including "
        "administrative collection fees) deducted in full as a PNA increase "
        "under Minn. Stat. § 256B.35, subd. 1(d) and MN DHS EPM § 2.4.2.5.1. "
        "Use mn_medicaid_ltss_garnished_child_support for child support "
        "garnishments subject to the $250/month cap under subd. 1(c)."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.35#stat.256B.35.1",
        "https://hcopub.dhs.state.mn.us/epm/2_4_2_5_1.htm",
    )

    def formula(person, period, parameters):
        return 0
