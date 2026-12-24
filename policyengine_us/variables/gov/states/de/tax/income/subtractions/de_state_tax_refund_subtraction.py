from policyengine_us.model_api import *


class de_state_tax_refund_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Delaware State income tax refund subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.DE
    documentation = (
        "Refunds of Delaware State income tax included in federal adjusted "
        "gross income. salt_refund_income does not say who paid the refund, so "
        "all of it counts as Delaware's except the amount entered in "
        "de_non_delaware_tax_refund_income."
    )
    # 30 Del. C. 1106(b)(9)
    reference = "https://delcode.delaware.gov/title30/c011/sc02/index.html"

    def formula(person, period, parameters):
        refund_income = person("salt_refund_income", period)
        not_delaware = person("de_non_delaware_tax_refund_income", period)
        return max_(refund_income - not_delaware, 0)
