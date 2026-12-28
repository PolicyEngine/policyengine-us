from policyengine_us.model_api import *


class ct_tfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Connecticut Temporary Family Assistance (TFA) due to income"
    definition_period = MONTH
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/state-plans-and-federal-reports/tanf-state-plan/ct-tanf-state-plan-2024---2026---41524-amendment.pdf#page=10"
    defined_for = StateCode.CT

    def formula(spm_unit, period, parameters):
        is_tanf_enrolled = spm_unit("is_tanf_enrolled", period)
        # New applicant income check
        countable_income_at_application = spm_unit(
            "ct_tfa_countable_income_at_application", period
        )
        need_standard = spm_unit("ct_tfa_need_standard", period)
        # Income must be below DSS's standard of need, a whole-dollar amount.
        # ct_tfa_need_standard keeps cents before March 2025, so round it up.
        income_eligible_at_application = countable_income_at_application < np.ceil(
            need_standard
        )
        # From January 2024, the first month above the guideline counts
        # toward the six consecutive months allowed by CGS § 17b-112(d)(2).
        within_limit = spm_unit("ct_tfa_recipient_within_income_limit", period)
        continuing = within_limit & spm_unit("ct_tfa_disregard_month", period)
        if continuing.any():
            p = parameters(period).gov.states.ct.dss.tfa.income.recipient
            months = int(p.earnings_disregard_months)
            for months_ago in range(1, months + 1):
                month = period.offset(-months_ago, MONTH)
                continuing = continuing & spm_unit("ct_tfa_disregard_month", month)
                if not continuing.any():
                    break
                # Six prior months exhaust the disregard. An earlier month
                # over the recipient limit ends it even sooner.
                if months_ago == months:
                    within_limit = within_limit & ~continuing
                else:
                    prior_limit = spm_unit(
                        "ct_tfa_recipient_within_income_limit", month
                    )
                    within_limit = within_limit & (~continuing | prior_limit)
                    continuing = continuing & prior_limit
                    if not continuing.any():
                        break
        return where(is_tanf_enrolled, within_limit, income_eligible_at_application)
