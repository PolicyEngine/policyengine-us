from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.tax.income.wi_schedule_wd_lines import (
    wi_schedule_wd_lines,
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
        return wi_schedule_wd_lines(tax_unit, period, parameters).line_18
