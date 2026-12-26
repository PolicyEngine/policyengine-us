from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class ct_ui_paid_weeks(Variable):
    documentation = """
    Weeks with regular Connecticut UI payments, including the last payment
    that exhausts the balance. For shared children the model assumes both
    claims start together and the head claims first. The spouse gets the
    allowance for paid weeks beyond the head's. Less overlap can entitle
    the family to more weeks of allowances.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI weeks with regular benefits"
    unit = "week"
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance
        weeks = clip(person("weeks_unemployed", period), 0, p.benefit_year_weeks)
        regular = person("ct_ui_weekly_payable", period)
        maximum = person("ct_ui_maximum_benefit_amount", period)
        payable = whole_cents(regular) > 0
        until_exhausted = np.ceil(maximum / where(payable, regular, 1))
        return where(payable, min_(weeks, until_exhausted), 0)
