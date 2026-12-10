from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income.adjusted_gross_income._nj_category_loss_offset import (
    nj_category_loss_offset,
)


class nj_gambling_loss_offset(Variable):
    value_type = float
    entity = Person
    label = "New Jersey gambling losses offset against gambling winnings"
    unit = USD
    documentation = (
        "The part of a person's gambling winnings that gambling and lottery "
        "losses of the same year offset in New Jersey gross income (NJ-1040 "
        "line 24, net gambling winnings, category g). Losses reduce winnings "
        "only down to zero and never reduce income in another category. The "
        "federal 90% limit does not apply. On a joint return, losses left "
        "after offsetting a spouse's own winnings offset the other spouse's "
        "winnings, since line 24 combines both. The gambling inputs do not "
        "separate New Jersey Lottery prizes of $10,000 or less, which New "
        "Jersey does not tax."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:5-1(g)
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-5-1/",
        # N.J.S.A. 54A:5-2
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53569/53634",
        # TB-20(R), Gambling Winnings or Losses
        "https://www.nj.gov/treasury/taxation/pdf/pubs/tb/tb20r.pdf#page=1",
        # 2021 NJ-1040 instructions, reporting losses and line 24
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2021/1040i.pdf#page=9",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2021/1040i.pdf#page=20",
        # 2026 NJ-1040 instructions, reporting losses and line 24
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=9",
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=21",
    )
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        return nj_category_loss_offset(
            person,
            period,
            person("gambling_winnings", period),
            person("gambling_losses", period),
        )
