from policyengine_us.model_api import *


class withdrawals_from_529_plans(Variable):
    value_type = float
    entity = TaxUnit
    label = "Withdrawals from 529 plans"
    unit = USD
    documentation = (
        "Amount taken out this year, for any purpose, of 529 savings plans that "
        "the filer or spouse owns or paid into. Leave out transfers and "
        "rollovers to another 529 plan, and count none from another plan in "
        "investment_in_529_plan. Minnesota's "
        "529 credit and subtraction count investment_in_529_plan less this "
        "amount, so enter the investment before withdrawals."
    )
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0684#stat.290.0684.1"
