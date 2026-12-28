from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.payment.nh_ccap_payment_rate import (
    _later_rate,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_enrollment_status import (
    NHCCAPEnrollmentStatus,
)


class nh_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Hampshire Child Care Scholarship Program benefit amount"
    definition_period = MONTH
    defined_for = "nh_ccap_eligible"
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap
        person = spm_unit.members
        weeks_per_month = WEEKS_IN_YEAR / MONTHS_IN_YEAR

        weekly_rate = person("nh_ccap_payment_rate", period)
        disability_supplement = person("nh_ccap_disability_supplement", period)

        # Per-child pre-subsidy weekly expense
        annual_expense = person("pre_subsidy_childcare_expenses", period.this_year)
        weekly_expense = annual_expense / WEEKS_IN_YEAR

        # He-C 6910.17(e): payment = min(charge, WSR) - cost share
        capped_rate = min_(weekly_expense, weekly_rate)

        # He-C 6910.07(r) bars both the base payment and the supplement.
        exempt_center_bar = p.payment.requires_payable_rate & person(
            "nh_ccap_underage_for_exempt_center", period
        )

        # He-C 6910.18(f): divide the share among eligible children with a
        # provider link. A bill approximates a link when the status is unknown.
        is_eligible_child = person("nh_ccap_eligible_child", period)
        enrollment = person("nh_ccap_enrollment_status", period)
        is_enrolled = (enrollment == NHCCAPEnrollmentStatus.LINKED) | (
            (enrollment == NHCCAPEnrollmentStatus.UNKNOWN) & (annual_expense > 0)
        )
        can_share_cost = is_eligible_child & where(
            p.cost_share.split_among_enrolled_children,
            is_enrolled & ~exempt_center_bar,
            True,
        )
        n_sharing_cost = spm_unit.sum(can_share_cost)
        family_cost_share = spm_unit("nh_ccap_cost_share", period)
        per_child_cost_share = where(
            n_sharing_cost > 0, family_cost_share / max_(n_sharing_cost, 1), 0
        )
        per_child_cost_share_broadcast = spm_unit.project(per_child_cost_share)

        # He-C 6910.17(g): disability supplement adds to the standard rates, outside
        # the min. Those rates pay for care, so a child with no charge draws none.
        base_payment = max_(capped_rate - per_child_cost_share_broadcast, 0)
        # Apply the cap and cost share separately for each rate, then
        # weight the weekly amounts by calendar days at each rate.
        change = _later_rate(person, period, parameters)
        if change is not None:
            later_rate, fraction = change
            later_base = max_(
                min_(weekly_expense, later_rate) - per_child_cost_share_broadcast, 0
            )
            base_payment = base_payment + fraction * (later_base - base_payment)

        per_child_weekly_payment = base_payment + disability_supplement * (
            annual_expense > 0
        )
        per_child_monthly_payment = (
            per_child_weekly_payment
            * weeks_per_month
            * can_share_cost
            * ~exempt_center_bar
        )
        return spm_unit.sum(per_child_monthly_payment)
