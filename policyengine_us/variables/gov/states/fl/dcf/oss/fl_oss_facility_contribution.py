from policyengine_us.model_api import *


class fl_oss_facility_contribution(Variable):
    value_type = float
    entity = Person
    label = "Florida OSS voluntary third-party contributions for care"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2017/409.212",
        "https://www.flsenate.gov/Laws/Statutes/2026/409.212",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=41",
    )
    documentation = """
    Total paid voluntarily to the provider for this resident this month.
    Include public housing rent vouchers even if issued to the resident.
    Exclude required payments and cash gifts to the resident. Report each
    spouse's share separately. Omit these contributions from other income.
    """

    def formula(person, period, parameters):
        return 0
