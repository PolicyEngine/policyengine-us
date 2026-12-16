from policyengine_us.model_api import *


class mn_mfip_child_support_paid(Variable):
    value_type = float
    entity = Person
    label = "Minnesota MFIP deductible child support paid before the income cap"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/laws/1997/0/85/",
        "https://www.revisor.mn.gov/laws/2014/0/312/#laws.28.19.0",
        "https://www.revisor.mn.gov/statutes/cite/142G.16",
    )

    def formula_1998_01_01(person, period, parameters):
        paid = max_(person("mn_mfip_child_support_expense", period), 0)
        needs_modification = person(
            "mn_mfip_child_support_order_needs_modification", period
        )
        return where(needs_modification, 0, paid)

    def formula_2015_10_01(person, period, parameters):
        return max_(person("mn_mfip_child_support_expense", period), 0)
