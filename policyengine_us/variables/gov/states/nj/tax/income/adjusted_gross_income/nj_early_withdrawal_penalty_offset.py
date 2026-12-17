from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income.adjusted_gross_income._nj_category_loss_offset import (
    nj_category_loss_offset,
)


class nj_early_withdrawal_penalty_offset(Variable):
    value_type = float
    entity = Person
    label = "New Jersey early withdrawal penalty offset against interest"
    unit = USD
    documentation = (
        "The part of a person's interest income that a penalty for "
        "withdrawing a time deposit early offsets in New Jersey gross income "
        "(NJ-1040 line 16a, category e). The penalty reduces only interest "
        "New Jersey taxes, down to zero, and never income in another "
        "category; interest on U.S. obligations, which New Jersey subtracts "
        "separately, is not offset. On a joint return, a penalty left after "
        "offsetting a spouse's own interest offsets the other spouse's "
        "interest, since line 16a combines both."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:5-1(e)
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-5-1/",
        # N.J.S.A. 54A:5-2
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53569/53634",
        # 2021 NJ-1040 instructions, line 16a, forfeiture penalty
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2021/1040i.pdf#page=12",
        # 2026 NJ-1040 instructions, line 16a, forfeiture penalty
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=12",
    )
    defined_for = StateCode.NJ

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.gross_income
        # Interest New Jersey taxes: federal taxable interest less the
        # interest on U.S. obligations that New Jersey subtracts separately.
        taxed_interest = person("taxable_interest_income", period) - add(
            person, period, p.claim_of_right_category_exempt_sources.interest
        )
        return nj_category_loss_offset(
            person,
            period,
            taxed_interest,
            person("early_withdrawal_penalty", period),
        )
