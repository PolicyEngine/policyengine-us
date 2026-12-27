from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class me_ui_paid_weeks(Variable):
    documentation = """
    Weeks with regular Maine UI payments, including the last payment
    that exhausts the balance. The head claims shared children first, and the
    spouse gets the allowance for paid weeks in which the head isn't paid,
    except under the terms before October 18, 2021 (me_ui_dependent_allowance).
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
        maximum = person("me_ui_maximum_benefit_amount", period)
        payable = whole_cents(regular) > 0
        until_exhausted = np.ceil(maximum / where(payable, regular, 1))
        return where(payable, min_(weeks, until_exhausted), 0)
