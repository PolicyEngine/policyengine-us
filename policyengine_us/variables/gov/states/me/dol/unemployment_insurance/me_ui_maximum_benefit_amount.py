from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


class me_ui_maximum_benefit_amount(Variable):
    documentation = """
    Maine UI maximum regular benefit amount for a benefit year.

    Dependents' benefits are paid on top of this cap for each week a regular
    benefit is paid, so me_ui adds them separately.
    """

    value_type = float
    entity = Person
    label = "Maine UI maximum regular benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = ("https://www.legislature.maine.gov/statutes/26/title26sec1191.html",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance.mba
        wba = person("me_ui_weekly_benefit_amount", period)
        wages = max_(claim_wages(person)("me_ui_base_period_wages", period), 0)
        regular_cap = min_(wba * p.max_weeks, np.round(wages * p.wage_share))
        return max_(regular_cap, p.exhaustion_floor)
