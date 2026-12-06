from policyengine_us.model_api import *


class mn_medicaid_ltss_garnished_child_support_family_allowance_overlap(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Medicaid LTSS garnished child support already deducted as family allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Portion of monthly court-ordered garnished child support already "
        "deducted as a monthly child allowance under Minn. Stat. § 256B.0575, "
        "subd. 1(a)(5) (mn_medicaid_ltss_family_allowance) for the same child. "
        "Under Minn. Stat. § 256B.35, subd. 1(c), this overlapping portion is "
        "excluded before applying the $250/month child-support PNA cap."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.35#stat.256B.35.1",
        "https://hcopub.dhs.state.mn.us/epm/2_4_2_5_1.htm",
    )

    def formula(person, period, parameters):
        return 0
