from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class sc_net_capital_gain_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "South Carolina net capital gain deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = (
        "https://dor.sc.gov/forms-site/Forms/IITPacket_2021.pdf#page=15",
        "https://www.scstatehouse.gov/code/t12c006.php",
        # South Carolina Code of Laws Section 12-6-1150 (A)
    )

    def formula(tax_unit, period, parameters):
        # S.C. Code 12-6-1150(A) deducts 44% of the net capital gain included
        # in the individual's federal taxable income. A tax unit dependent's
        # gains are on the dependent's own return, so only the head's and
        # spouse's gains count. Capital gain distributions qualify too (2025
        # SC1040 book, line i).
        lines = filer_schedule_d_lines(tax_unit, period)
        base = max_(0, min_(lines.line_15, lines.line_16))
        p = parameters(period).gov.states.sc.tax.income.deductions.net_capital_gain
        return base * p.rate
