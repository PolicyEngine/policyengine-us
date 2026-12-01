from policyengine_us.model_api import *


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

        # He-C 6910.18(f): divide the cost share among eligible enrolled children.
        # A charge or reported care hours indicates enrollment with a payable provider.
        is_eligible_child = person("nh_ccap_eligible_child", period)
        has_payable_rate = weekly_rate > 0
        care_hours = person("childcare_hours_per_week", period.this_year)
        is_enrolled = (
            is_eligible_child
            & has_payable_rate
            & ((annual_expense > 0) | (care_hours > 0))
        )
        n_sharing_cost = spm_unit.sum(
            where(
                p.cost_share.split_among_enrolled_children,
                is_enrolled,
                is_eligible_child,
            )
        )
        family_cost_share = spm_unit("nh_ccap_cost_share", period)
        per_child_cost_share = where(
            n_sharing_cost > 0, family_cost_share / max_(n_sharing_cost, 1), 0
        )
        per_child_cost_share_broadcast = spm_unit.project(per_child_cost_share)

        # He-C 6910.17(g): disability supplement adds to the standard rates, outside
        # the min. Those rates pay for care, so a child with no charge draws none.
        base_payment = max_(capped_rate - per_child_cost_share_broadcast, 0)
        per_child_weekly_payment = base_payment + disability_supplement * (
            annual_expense > 0
        )
        # He-C 6910.07(r) bars the full payment when the provider cannot be paid.
        per_child_weekly_payment = where(
            p.payment.requires_payable_rate & ~has_payable_rate,
            0,
            per_child_weekly_payment,
        )
        per_child_monthly_payment = (
            per_child_weekly_payment * weeks_per_month * is_eligible_child
        )
        return spm_unit.sum(per_child_monthly_payment)
