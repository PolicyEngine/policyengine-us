from policyengine_us.model_api import *


class mt_tanf_farm_and_partnership_profit(Variable):
    value_type = float
    entity = Person
    label = "Montana TANF profit from a farm and from working in a partnership"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Each of the two counts with at least zero, so a loss lowers no other "
        "income. The passive part of a partnership's profit isn't profit from "
        "an activity in which the person is engaged. A total entered as "
        "partnership_s_corp_income doesn't say what it is and stays out."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.402",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        farm = max_(person("farm_operations_income", period), 0)
        share = person("partnership_income", period)
        passive = max_(person("passive_partnership_s_corp_income", period), 0)
        # Schedule K-1, box 14, for a partner whose share isn't entered.
        from_work = max_(person("partnership_self_employment_net_earnings", period), 0)
        return farm + where(share == 0, from_work, max_(share - passive, 0))
