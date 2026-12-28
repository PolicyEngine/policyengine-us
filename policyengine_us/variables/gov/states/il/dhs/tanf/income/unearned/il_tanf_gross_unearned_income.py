from policyengine_us.model_api import *


class il_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Illinois Temporary Assistance for Needy Families (TANF) gross unearned income"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15259",  # PM 08-01-07
        "https://www.dhs.state.il.us/page.aspx?item=15196",  # WAG 08-01-01-b
    )

    def formula(person, period, parameters):
        # PM 08-01-07 budgets gross unearned income, so a negative source can't
        # cancel another source or anyone else's income. WAG 08-01-01-b on farm rent:
        # "There is no income available for the month expenses exceed gross rental
        # income."
        sources = parameters(period).gov.states.il.dhs.tanf.income.sources.unearned
        total = 0
        for source in sources:
            total = total + max_(person(source, period), 0)
        return total
