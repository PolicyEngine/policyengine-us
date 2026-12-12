from policyengine_us.model_api import *


class fl_tca_200_and_half_disregard_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Person eligible for Florida TCA's $200 and one-half earnings disregard"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=28",
    )
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.fl.dcf.tanf.income.disregard
        current_or_recent = person("fl_tca_is_enrolled", period)
        for months_ago in range(1, p.receipt_lookback_months + 1):
            receipt_month = period.offset(-months_ago)
            current_or_recent = current_or_recent | person(
                "fl_tca_received_cash_assistance", receipt_month
            )

        # DCF 2420.0315 tests the filing unit's income after each earner's
        # standard disregard against its payment standard.
        earnings = person("fl_tca_gross_earned_income", period)
        after_standard = person.spm_unit.sum(max_(earnings - p.standard_disregard, 0))
        unearned = person.spm_unit.sum(person("tanf_gross_unearned_income", period))
        payment_standard = person.spm_unit("fl_tca_payment_standard", period)
        return current_or_recent | (after_standard + unearned < payment_standard)
