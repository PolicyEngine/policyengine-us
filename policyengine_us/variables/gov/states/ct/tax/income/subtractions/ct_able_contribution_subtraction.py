from policyengine_us.model_api import *


class ct_able_contribution_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut ABLE account contribution subtraction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Clause (xxxiv) covers contributions to accounts in Connecticut's ABLE "
        "program (Conn. Gen. Stat. 3-39k to 3-39q). The able_contributions "
        "input does not record the program, so the model assumes every "
        "contribution went to a Connecticut account."
    )
    reference = (
        # Sec. 12-701(a)(20)(B)(xxxiv)
        "https://www.cga.ct.gov/current/pub/chap_229.htm#sec_12-701",
        # Schedule 1, Line 48d
        "https://portal.ct.gov/-/media/drs/forms/2026/income/2026-ct-1040-instructions_1226.pdf#page=10",
    )
    defined_for = StateCode.CT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ct.tax.income.subtractions.able
        contributions = tax_unit("able_contributions", period)
        filing_status = tax_unit("filing_status", period)
        return min_(contributions, p.cap[filing_status])
