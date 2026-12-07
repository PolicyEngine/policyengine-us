from policyengine_us.model_api import *


class mn_cwfc_ctc_amount(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child tax credit amount before the joint phase-out"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0661#stat.290.0661.2",
        "https://www.revisor.mn.gov/statutes/cite/290.0661#stat.290.0661.3",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cwfc-25.pdf#page=1",
    )
    # Minn. Stat. 290.0661, subd. 2 requires eligibility for the working
    # family credit, even when earned income is too low to produce one.
    defined_for = "mn_wfc_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cwfc.ctc
        qualifying_children = add(
            tax_unit,
            period,
            ["mn_child_and_working_families_credits_ctc_eligible_child"],
        )
        return qualifying_children * p.amount
