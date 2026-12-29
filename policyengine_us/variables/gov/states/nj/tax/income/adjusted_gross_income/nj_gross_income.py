from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income.adjusted_gross_income._nj_category_loss_offset import (
    nj_category_line_share,
)


class nj_gross_income(Variable):
    value_type = float
    entity = Person
    label = "New Jersey gross income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-5-1/",
        "https://www.nj.gov/treasury/taxation/pdf/current/1040.pdf",
        # N.J.S.A. 54A:5-2
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53569/53634",
        # 2021 NJ-1040 instructions, reporting losses, Schedule NJ-DOP line 4
        # and Schedule NJ-BUS-1 line 4 of each part
        # PDF pages 9, 14, 18-19
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2021/1040i.pdf#page=9",
        # 2026 NJ-1040 instructions, same sections
        # PDF pages 9, 14, 19-20
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=9",
    )
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.gross_income
        # Add in 64 bits. Each addition in 32 bits can round by a fraction of a
        # cent, and this total is compared with the filing threshold to the
        # cent.
        total = np.zeros(person.count, dtype=np.float64)
        for source in p.non_negative_sources:
            total += add(person, period, [source])
        # Loss-eligible categories per N.J.S. 54A:5-1: each is
        # summed within the category then clamped to $0 (N.J.S.A. 54A:5-2).
        # On a joint return the category line nets both spouses before the
        # floor, so each person holds a share of the netted line.
        # Interest and gambling winnings in non_negative_sources are already
        # net of early withdrawal penalties and gambling losses.
        cats = p.loss_eligible_categories
        for category in [
            cats.category_b,
            cats.category_c,
            cats.category_d,
            cats.category_h,
        ]:
            net = add(person, period, category)
            total = total + nj_category_line_share(person, period, net)
        # Partnership (k) and S corporation (p) income are netted and floored
        # separately.
        total = total + person("nj_partnership_s_corp_income", period)
        # A claim of right repayment offsets income of its own category,
        # not below zero (N.J.S.A. 54A:5-2).
        return total - person("nj_claim_of_right_offset", period)
