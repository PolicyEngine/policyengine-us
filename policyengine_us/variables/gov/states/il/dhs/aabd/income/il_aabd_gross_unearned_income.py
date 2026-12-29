from policyengine_us.model_api import *


class il_aabd_gross_unearned_income(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) gross unearned income"
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15425",
        "https://www.dhs.state.il.us/page.aspx?item=15348",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.100",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.il.dhs.aabd.income.sources.unearned
        # Budget receipts by source. A loss cannot offset support or pensions.
        receipts = 0
        for source in sources:
            name = "ssi_before_combined_limit" if source == "ssi" else source
            receipts = receipts + max_(person(name, period), 0)
        return receipts
