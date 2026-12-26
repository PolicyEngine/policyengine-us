from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_child_care_deduction import (
    care_caps,
    earlier_care_costs,
)
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_countable_income,
    fanf_gross_income,
    is_entered,
)


def passes_as_stored(spm_unit, period, parameters, payment_standard):
    # Whether the stored monthly amounts, which can be a tiny step too low, put
    # the family less than a cent below the payment standard, and it entered no
    # total for the month.
    p = parameters(period).gov.states.nh.dhhs.fanf.income
    person = spm_unit.members
    earned, unearned = [
        fanf_gross_income(person, period, parameters, name, earlier_rules=True)
        for name in ("tanf_gross_earned_income", "tanf_gross_unearned_income")
    ]
    full_time_cap, part_time_cap = care_caps(spm_unit, period, parameters)
    is_full_time = earned >= p.child_care_deduction.full_time_threshold
    cap = where(spm_unit.any(is_full_time), full_time_cap, part_time_cap)
    care = min_(earlier_care_costs(spm_unit, period), cap)
    disregard_rate = where(
        spm_unit("is_tanf_enrolled", period),
        p.earned_income_disregard.recipient_rate,
        p.earned_income_disregard.applicant_rate,
    )
    net_earned = max_(spm_unit.sum(earned) * (1 - disregard_rate) - care, 0)
    room = payment_standard - np.round(net_earned + spm_unit.sum(unearned), 10)
    has_yearly_income = spm_unit.any(
        (earned > 0) & ~is_entered(person, period, "tanf_gross_earned_income")
        | (unearned > 0) & ~is_entered(person, period, "tanf_gross_unearned_income")
    )
    has_net_entry = is_entered(
        spm_unit, period, "nh_fanf_countable_income_for_eligibility"
    )
    return (room > 0) & (room < 0.01) & has_yearly_income & ~has_net_entry


class nh_fanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF income eligible"
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-77-g.htm",
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/fam_htm/html/611_01_computing_eligibility_fam.htm",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        countable_income = fanf_countable_income(
            spm_unit,
            period,
            parameters,
            "nh_fanf_countable_income_for_eligibility",
            "nh_fanf_countable_earned_income_for_eligibility",
        )
        payment_standard = spm_unit("nh_fanf_payment_standard", period)
        # RSA 167:79 III(e) and FAM 611.01: net income must be less than
        # the payment standard.
        is_below = countable_income < payment_standard
        # He-W 652.05(a) counts weekly pay 4.33 times a month, a little less than
        # a twelfth of the year. So a family at the standard by its yearly amounts,
        # or less than a cent above it, can be below it. Only an entry for the
        # month tells. Without one, the family passes if it did as stored.
        is_at_standard = ~is_below & (countable_income - payment_standard < 0.01)
        if not is_at_standard.any():
            return is_below
        return is_below | (
            is_at_standard
            & passes_as_stored(spm_unit, period, parameters, payment_standard)
        )
