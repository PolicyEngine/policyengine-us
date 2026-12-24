from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class wi_capital_gain_loss_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin capital gain/loss subtraction from federal AGI"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleWDf.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2022/2022-ScheduleWDf.pdf#page=2",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/9",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/10/c",
        "https://www.law.cornell.edu/uscode/text/26/852#b_3_B",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleSB-Inst.pdf#page=2",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        # Schedule WD, Line 18: the filers' own net gain or loss. A
        # dependent's gains and losses are on the dependent's own return.
        net_gain_loss = tax_unit("wi_net_capital_gain_loss", period)
        totcg = max_(0, net_gain_loss)
        # Schedule WD, Line 17: the filers' own long-term part of Line 18.
        # Capital gain distributions retain their long-term character when
        # reported directly on Form 1040, without a federal Schedule D.
        ltcg_net = filer_schedule_d_lines(tax_unit, period).line_15
        # calculate Schedule WD, Line 20, the capital gain reduction
        p = parameters(period).gov.states.wi.tax.income.subtractions
        fraction = p.capital_gain.fraction
        cg_reduction = min_(totcg, max_(0, ltcg_net)) * fraction
        # calculate Schedule WD, Line 27, the WI reduced capital gain
        wi_cg = totcg - cg_reduction
        # calculate Schedule WD, Line 29a
        us_cg = totcg
        # calculate the Schedule SB capital gain subtraction (WD Line 29d)
        gain_subtraction = max_(0, us_cg - wi_cg)
        # Wis. Stat. 71.05(10)(c)2 sets Wisconsin's own limit on the net loss
        # that offsets ordinary income. Subtract the part of the filers' net
        # loss that is within that limit but above the federal one. This is
        # zero while the federal limit is at least Wisconsin's, as it is under
        # current law. wi_capital_gain_loss_addition covers a federal loss
        # above Wisconsin's. Like limited_capital_loss, this allows no loss
        # when a reform takes capital gains out of federal gross income.
        p_irs = parameters(period).gov.irs
        if "capital_gains" not in p_irs.gross_income.sources:
            return gain_subtraction
        net_loss = max_(0, -net_gain_loss)
        filing_status = tax_unit("filing_status", period)
        us_limit = p_irs.ald.loss.capital.max[filing_status]
        wi_capital_loss = tax_unit("wi_capital_loss", period)
        excess_loss = max_(0, wi_capital_loss - min_(net_loss, us_limit))
        return gain_subtraction + excess_loss
