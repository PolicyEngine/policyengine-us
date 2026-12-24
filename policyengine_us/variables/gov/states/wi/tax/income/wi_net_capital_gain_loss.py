from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class wi_net_capital_gain_loss(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin net capital gain or loss"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Schedule WD line 18: the head's and spouse's short-term and "
        "long-term capital gains and losses, with capital gain "
        "distributions, before the 30% reduction of a gain and the limit on "
        "a loss. Negative for a net loss. A tax unit dependent's gains and "
        "losses are on the dependent's own return, as in federal adjusted "
        "gross income."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/10/c",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleWDf.pdf#page=2",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        lines = filer_schedule_d_lines(tax_unit, period)
        # Schedule WD, lines 8 and 17. This adds the two lines instead of
        # reading line_16, which follows a supplied net_capital_gains that
        # federal adjusted gross income does not read.
        return lines.line_7 + lines.line_15
