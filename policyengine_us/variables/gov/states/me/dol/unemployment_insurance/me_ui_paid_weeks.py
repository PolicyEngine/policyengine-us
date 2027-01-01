from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_benefits_already_paid import (
    benefits_left,
)


class me_ui_paid_weeks(Variable):
    documentation = """
    Weeks with regular Maine UI payments, including the last payment
    that exhausts the balance. For a claim from last year, the balance is what
    me_ui_benefits_already_paid leaves of the maximum benefit amount. The head
    claims shared children first, and the spouse gets the allowance for paid
    weeks in which the head isn't paid. me_ui names the exceptions.
    A claim's paid weeks begin after its waiting week. A claim that began seven
    or more days before January 1 is paid from the week that is open on January 1.
    Unless both filers enter unemployment_insurance_benefit_year_start_day,
    the model takes both claims to start together. Less overlap can entitle
    the family to more weeks of allowances.
    """

    value_type = float
    entity = Person
    label = "Maine UI weeks with regular benefits"
    unit = "week"
    definition_period = YEAR
    defined_for = "me_ui_monetarily_eligible"
    reference = "https://www.legislature.maine.gov/statutes/26/title26sec1191.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        regular = person("me_ui_weekly_regular_payable", period)
        payable = whole_cents(regular) > 0
        left = benefits_left(person, period)
        until_exhausted = np.ceil(left / where(payable, regular, 1))
        return where(payable, min_(weeks, until_exhausted), 0)
