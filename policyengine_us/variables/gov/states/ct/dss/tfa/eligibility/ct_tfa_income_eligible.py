from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.dss.tfa.income._income import (
    ANNUAL_CENTS,
    application,
    cents,
    countable_unearned,
    documented_earnings,
    earnings,
    entered,
    guideline,
    threshold,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import is_enrolled


class ct_tfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Connecticut Temporary Family Assistance (TFA) due to income"
    definition_period = MONTH
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10"
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        # CGS § 17b-112(d)(2). Count up to six months from last year.
        # If aid began then, any member's gross earnings entry counts,
        # including a yearly total. Carry a closure from anywhere in last
        # year only while every earner reports pay by month.
        streak = np.zeros(spm_unit.count, dtype=int)
        documented_streak = np.zeros_like(streak)
        terminated = np.zeros(spm_unit.count, dtype=bool)
        months = parameters(
            period
        ).gov.states.ct.dss.tfa.income.recipient.disregard_months
        january = 1 - period.start.month
        start = january - 12 if months else 0
        began = np.zeros(spm_unit.count, dtype=bool)
        before = began
        for offset in range(start, 1):
            month = period.offset(offset)
            p = parameters(month).gov.states.ct.dss.tfa
            recipient = p.income.recipient
            # The family can have lived in another state last year.
            state = spm_unit.household("state_code", month.this_year)
            enrolled = is_enrolled(spm_unit, month) & (state == StateCode.CT)
            if offset >= january - months:
                began = enrolled & (began | ~before)
            before = enrolled
            if offset and not np.any(enrolled | terminated):
                streak.fill(0)
                documented_streak.fill(0)
                continue

            # Earlier months only need the application test if a closed
            # claim could start again. Earnings history is per unit. Entered
            # enrollment alone doesn't reopen a closed claim.
            qualifies = np.zeros(spm_unit.count, dtype=bool)
            if not offset or np.any(terminated):
                need = spm_unit("ct_tfa_need_standard", month).astype(np.float64)
                if not p.payment.regional_in_effect:
                    need = np.ceil(need)
                need_cents = np.rint(need * ANNUAL_CENTS)
                name = "ct_tfa_countable_income_at_application"
                income = application(spm_unit, month, parameters)
                override = entered(spm_unit, name, month)
                if override is not False:
                    income = where(override, cents(spm_unit(name, month)) * 12, income)
                qualifies = income < need_cents

            earned = earnings(spm_unit.members, month, parameters)
            gross = spm_unit.sum(earned)
            fpg = guideline(spm_unit, month)
            limit = threshold(
                fpg, recipient.income_limit_rate, p.payment.round_standards
            )
            continuing = gross <= limit
            if not offset and recipient.unearned_test:
                continuing &= (
                    countable_unearned(spm_unit, month, parameters) < need_cents
                )
            if recipient.disregard_months:
                high = enrolled & (gross > fpg)
                # A month above the limit uses up the whole disregard.
                used_up = recipient.disregard_months + 1
                over_limit = enrolled & (gross > limit)
                known = True
                if offset < january:
                    known = documented_earnings(spm_unit, month, parameters, earned)
                    documented_streak = where(high & known, documented_streak + 1, 0)
                    closed = (over_limit & known) | (documented_streak >= used_up)
                    by_month = entered(
                        spm_unit.members, "tanf_gross_earned_income", month
                    )
                    reported = by_month is not False and spm_unit.any(by_month)
                    high &= (offset >= january - months) & (~began | reported)
                streak = where(high, streak + 1, 0)
                streak = where(high & over_limit, max_(streak, used_up), streak)
                if offset >= january:
                    closed = streak >= used_up
                terminated = (terminated & ~qualifies & known) | closed
                continuing &= ~terminated
        return where(enrolled, continuing, qualifies)
