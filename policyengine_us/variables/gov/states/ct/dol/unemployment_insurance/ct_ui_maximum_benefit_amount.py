from policyengine_us.model_api import *


class ct_ui_maximum_benefit_amount(Variable):
    """Connecticut UI maximum benefit amount under Conn. Gen. Stat. § 31-231b:
    no individual receives benefits in a benefit year in excess of twenty-six
    times the total unemployment benefit rate. Connecticut has no
    share-of-base-period-wages limit and no unemployment-rate duration
    schedule.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231b",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.mba
        weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
        return p.wba_multiple * weekly_benefit_amount
