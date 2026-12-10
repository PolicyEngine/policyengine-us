from policyengine_us.model_api import *


class ak_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://web.archive.org/web/20231002185824id_/http://www.touchngo.com/lglcntr/akstats/Statutes/Title23/Chapter20/Section360.htm",
        "https://web.archive.org/web/20231003175857id_/http://www.touchngo.com/lglcntr/akstats/Statutes/Title23/Chapter20/Section505.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.partial
        weekly = person("ak_ui_weekly_benefit_amount", period)
        allowance = person("ak_ui_dependent_allowance", period)
        earnings = person("ak_ui_gross_weekly_earnings", period)
        reduction = p.reduction_rate * max_(earnings - p.disregard, 0)
        benefit = np.ceil(max_(weekly - reduction, 0))
        below_limit = earnings < p.earnings_limit_multiplier * weekly + p.disregard
        return where(below_limit & (benefit > 0), benefit + allowance, 0)
