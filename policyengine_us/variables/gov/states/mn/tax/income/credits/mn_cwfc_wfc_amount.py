from policyengine_us.model_api import *


class mn_cwfc_wfc_amount(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota working family credit amount before the joint phase-out"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0671#stat.290.0671.1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cwfc-25.pdf#page=1",
    )
    defined_for = "mn_wfc_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cwfc.wfc
        # Schedule M1CWFC, line 2 takes earned income from federal EIC
        # Worksheet B: both spouses' earnings combined, with a net
        # self-employment loss subtracted, and not less than zero.
        earnings = tax_unit("eitc_earned_income", period)
        phase_in_credit = p.phase_in.calc(earnings)
        qualifying_older_children = tax_unit(
            "mn_cwfc_qualifying_older_children", period
        )
        additional_credit = p.additional.amount.calc(qualifying_older_children)
        return phase_in_credit + additional_credit
