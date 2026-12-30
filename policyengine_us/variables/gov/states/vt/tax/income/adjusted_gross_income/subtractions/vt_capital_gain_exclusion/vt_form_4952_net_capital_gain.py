from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class vt_form_4952_net_capital_gain(Variable):
    value_type = float
    entity = TaxUnit
    label = "Form 4952 line 4e net capital gain for Vermont"
    documentation = (
        "Enter federal Form 4952 line 4e for the filers, including zero if "
        "none of their gains are from property held for investment. When "
        "omitted, all net long-term capital gain is treated as investment gain, "
        "except the gains entered as noninvestment."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VT
    reference = "https://www.irs.gov/pub/irs-prior/f4952--2025.pdf#page=1"

    def formula(tax_unit, period):
        lines = filer_schedule_d_lines(tax_unit, period)
        noninvestment = max_(
            0,
            tax_unit_non_dep_add(
                tax_unit, period, ["long_term_noninvestment_capital_gains"]
            ),
        )
        return max_(0, min_(lines.line_15, lines.line_16) - noninvestment)
