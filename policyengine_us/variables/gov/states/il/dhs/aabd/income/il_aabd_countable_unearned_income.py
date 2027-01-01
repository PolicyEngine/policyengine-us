from policyengine_us.model_api import *


class il_aabd_countable_unearned_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = (
        "Illinois Aid to the Aged, Blind or Disabled (AABD) countable unearned income"
    )
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.100",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.120",
        "https://www.dhs.state.il.us/page.aspx?item=15350",
        "https://www.dhs.state.il.us/page.aspx?item=15419",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        gross_unearned_income = person("il_aabd_gross_unearned_income", period)
        wage_disregard = person(
            "il_aabd_flat_exemption_excess_over_unearned_income", period
        )
        unearned_disregard = p.flat - wage_disregard
        # 113.120(a) excludes long-term group care from the flat exemption.
        resident = person("il_aabd_long_term_care_resident", period)
        return where(
            resident,
            gross_unearned_income,
            max_(gross_unearned_income - unearned_disregard, 0),
        )
