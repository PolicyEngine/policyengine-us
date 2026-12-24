from policyengine_us.model_api import *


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
        # calculate Schedule WD, Line 8
        stcg_net = add(tax_unit, period, ["short_term_capital_gains"])
        # calculate Schedule WD, Line 17
        # Capital gain distributions retain their long-term character when
        # reported directly on Form 1040, without a federal Schedule D.
        ltcg_net = add(
            tax_unit, period, ["long_term_capital_gains", "non_sch_d_capital_gains"]
        )
        # calculate Schedule WD, Line 18
        totcg = max_(0, stcg_net + ltcg_net)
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
        # loss within that limit that federal AGI did not deduct. The federal
        # limit has never been below Wisconsin's, so this is zero unless a
        # reform lowers the federal one; wi_capital_gain_loss_addition covers
        # the opposite case. Like limited_capital_loss, this nets capital gain
        # distributions, leaves out dependents, and allows no loss when a
        # reform takes capital gains out of federal gross income.
        gross_income_sources = parameters(period).gov.irs.gross_income.sources
        if "capital_gains" not in gross_income_sources:
            return gain_subtraction
        net_loss = tax_unit_non_dep_sum("capital_losses", tax_unit, period) - tax_unit(
            "capital_losses_allowed_against_gains", period
        )
        wi_loss = min_(net_loss, tax_unit("wi_capital_loss_limit", period))
        us_loss = tax_unit("limited_capital_loss", period)
        return gain_subtraction + max_(0, wi_loss - us_loss)
