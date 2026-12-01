from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.unearned.me_tanf_cash_gifts import (
    cash_gift_receipts,
)


class me_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Maine Temporary Assistance for Needy Families (TANF) gross unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.mainelegislature.org/legis/statutes/22/title22sec3762.html",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-11/TANF%20126A%20Rule%20Pages%20%28Clean%29%20.pdf#page=6",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf.income.sources
        gifts = cash_gift_receipts(person, period)
        return add(person, period, p.unearned + p.unearned_additions) + gifts
