from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income.adjusted_gross_income._nj_category_loss_offset import (
    nj_category_line_share,
)


class nj_partnership_s_corp_income(Variable):
    value_type = float
    entity = Person
    label = "New Jersey partnership and S corporation income"
    unit = USD
    documentation = (
        "A person's distributive share of partnership income (category k, "
        "NJ-1040 line 21) plus net pro rata share of S corporation income "
        "(category p, line 22). Each category nets its own income and "
        "losses and a net loss is reported as zero, so a partnership loss "
        "never reduces S corporation income or the reverse. On a joint "
        "return each line nets both spouses before the floor, so a spouse's "
        "partnership loss offsets the other spouse's partnership income; "
        "each spouse holds a share of the netted line in proportion to their "
        "own net income. When neither partnership_income nor s_corp_income "
        "is supplied, partnership_s_corp_income may be a combined amount "
        "entered directly (as the TAXSIM emulator and older datasets do), "
        "and that amount, netted with a spouse's combined amount and floored "
        "at zero, is used instead; losses netted inside it cannot be "
        "separated."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:5-1(k) and (p)
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-5-1/",
        # N.J.S.A. 54A:5-2
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53569/53634",
        # 2021 NJ-1040 instructions, reporting losses and Schedule NJ-BUS-1
        # Parts II and III, line 4
        # PDF pages 9, 18-19
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2021/1040i.pdf#page=9",
        # 2026 NJ-1040 instructions, same sections
        # PDF pages 9, 19-20
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=9",
    )
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        # N.J.S.A. 54A:5-2: "a net loss in one category of gross income may
        # not be applied against gross income in another category". Schedule
        # NJ-BUS-1 nets each category on its own line: "If the netted amount
        # is a loss, make no entry on line 21" (Part II) and "on line 22"
        # (Part III). Schedule NJ-BUS-1 is one schedule per return, so on a
        # joint return each line nets both spouses before the floor.
        # NOTE: partnership_s_corp_income adds the two parts, but it can be
        # set directly with both parts left at zero; once it is an input for
        # anyone in a simulation, everyone else holds its default of zero, so
        # the parts decide whenever either is nonzero.
        partnership_income = person("partnership_income", period)
        s_corp_income = person("s_corp_income", period)
        parts_supplied = (partnership_income != 0) | (s_corp_income != 0)
        combined = person("partnership_s_corp_income", period)
        return (
            nj_category_line_share(
                person, period, where(parts_supplied, partnership_income, 0)
            )
            + nj_category_line_share(
                person, period, where(parts_supplied, s_corp_income, 0)
            )
            + nj_category_line_share(person, period, where(parts_supplied, 0, combined))
        )
