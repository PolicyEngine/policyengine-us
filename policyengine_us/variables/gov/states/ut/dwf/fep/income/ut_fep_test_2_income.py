from policyengine_us.model_api import *


class ut_fep_test_2_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Utah FEP net income for the Standard Needs Budget test"
    unit = USD
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211"
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.income.deductions
        disregard = p.earned_income_disregard
        person = spm_unit.members
        recent_receipt = False
        enrolled_now = person.spm_unit("is_tanf_enrolled", period)
        # Take the oldest month first. Then each month finds the ones before it
        # calculated, and the calls don't nest through the whole year.
        for months_ago in range(int(disregard.lookback_months), 0, -1):
            month = period.offset(-months_ago)
            entry = person("ut_fep_received_cash_assistance", month)
            answer = entry.possible_values
            received = entry == answer.RECEIVED
            # Without an entry, reported TANF receipt or the model's own payment
            # decides. Read receives_tanf too: when another family in the run enters
            # is_tanf_enrolled, this one's reads false. The model's own payments stop
            # at January: a family whose wages stay above the limit can't enter the
            # program, so a blank year before counts as unpaid.
            paid = (
                enrolled_now
                | person.spm_unit("is_tanf_enrolled", month)
                | person.spm_unit("receives_tanf", month)
            )
            if month.start.year == period.start.year:
                paid = paid | (person.spm_unit("ut_fep", month) > 0)
            received = received | ((entry == answer.NOT_STATED) & paid)
            recent_receipt = recent_receipt | received
        earned = person("ut_fep_earned_income_after_work_expense", period)
        countable_earned = spm_unit.sum(earned * (1 - recent_receipt * disregard.rate))
        unearned = add(spm_unit, period, ["ut_fep_gross_unearned_income_person"])
        child_support = add(spm_unit, period, ["child_support_expense"])
        return countable_earned + unearned - child_support
