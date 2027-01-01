from policyengine_us.model_api import *


class il_aabd_flat_exemption_excess_over_unearned_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) flat exemption excess over unearned income"
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.120",
        "https://www.dhs.state.il.us/page.aspx?item=15350",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        gross_unearned_income = person("il_aabd_gross_unearned_income", period)
        # Outside-spouse support is a contribution and uses no disregard.
        contributions = add(person, period, ["alimony_income"])
        disregard_eligible_income = max_(gross_unearned_income - contributions, 0)
        # 113.120(a) excludes long-term group care from the flat exemption.
        resident = person("il_aabd_long_term_care_resident", period)
        return where(resident, 0, max_(p.flat - disregard_eligible_income, 0))
