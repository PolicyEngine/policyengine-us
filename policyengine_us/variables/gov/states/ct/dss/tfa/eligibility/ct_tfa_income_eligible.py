from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.dss.tfa.income._income import (
    ANNUAL_CENTS,
    application,
    cents,
    countable_unearned,
    earnings,
    entered,
    guideline,
    threshold,
)


class ct_tfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Connecticut Temporary Family Assistance (TFA) due to income"
    definition_period = MONTH
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10"
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        # A closed claim can only be tracked within the calendar year. A first
        # observed enrolled month need not have an observed application. The
        # consecutive months in CGS § 17b-112(d)(2) can start last year, if
        # its months are entered. If the aid began in the look-back, a yearly
        # amount can be pay from before it, so only pay by month counts.
        streak = np.zeros(spm_unit.count, dtype=int)
        terminated = np.zeros(spm_unit.count, dtype=bool)
        months = parameters(
            period
        ).gov.states.ct.dss.tfa.income.recipient.disregard_months
        start = 1 - period.start.month - int(months) if months else 0
        began = np.zeros(spm_unit.count, dtype=bool)
        before = began
        if start:
            earlier = period.offset(start - 1)
            state = spm_unit.household("state_code", earlier.this_year)
            before = spm_unit("is_tanf_enrolled", earlier) & (state == StateCode.CT)
        for offset in range(start, 1):
            month = period.offset(offset)
            p = parameters(month).gov.states.ct.dss.tfa
            recipient = p.income.recipient
            # The family can have lived in another state last year.
            state = spm_unit.household("state_code", month.this_year)
            enrolled = spm_unit("is_tanf_enrolled", month) & (state == StateCode.CT)
            began = enrolled & (began | ~before)
            before = enrolled
            if offset and not np.any(enrolled | terminated):
                streak.fill(0)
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

            gross = spm_unit.sum(earnings(spm_unit.members, month, parameters))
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
                streak = where(enrolled & (gross > fpg), streak + 1, 0)
                # A month above the limit uses up the whole disregard.
                used_up = recipient.disregard_months + 1
                over_limit = enrolled & (gross > limit)
                streak = where(over_limit, max_(streak, used_up), streak)
                if month.start.year < period.start.year and np.any(began):
                    by_month = entered(
                        spm_unit.members, "tanf_gross_earned_income", month
                    )
                    known = by_month is not False and spm_unit.any(by_month)
                    streak = where(began & ~np.asarray(known), 0, streak)
                if month.start.year == period.start.year:
                    terminated = (terminated & ~qualifies) | (streak >= used_up)
                continuing &= ~terminated
        return where(enrolled, continuing, qualifies)
