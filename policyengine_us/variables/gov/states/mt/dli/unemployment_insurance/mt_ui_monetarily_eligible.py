from policyengine_us.model_api import *


class mt_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets both of Montana's wage tests: the base-period
    tests (mt_ui_meets_base_period_test) and, for a claimant paid in an earlier
    benefit year, the MCA 39-51-2107 test of covered pay earned since the job
    loss behind that year's claim (mt_ui_meets_requalifying_test).
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Montana Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0050/0390-0510-0210-0050.html",
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0210/section_0070/0390-0510-0210-0070.html",
    )

    def formula(person, period, parameters):
        meets_base_period_test = person("mt_ui_meets_base_period_test", period)
        meets_requalifying_test = person("mt_ui_meets_requalifying_test", period)
        return meets_base_period_test & meets_requalifying_test
