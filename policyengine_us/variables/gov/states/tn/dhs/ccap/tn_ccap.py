from policyengine_us.model_api import *


class tn_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Tennessee CCAP benefit amount"
    definition_period = MONTH
    defined_for = "tn_ccap_eligible"
    reference = (
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-54.20170308.pdf#page=1",
        "https://www.tn.gov/content/dam/tn/human-services/documents/Reimbursement_Rate_Chart_1.1.26.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tn.dhs.ccap
        if not p.in_effect:
            return 0

        copay = spm_unit("tn_ccap_copay", period)
        # The rate chart sets a separate weekly rate for each child, from that
        # child's age category, provider type, county tier, and QRIS tier, so
        # the lesser-of comparison applies per child before summing. Pooling
        # the caps first would let one child's unused rate headroom cover
        # another child's above-rate charges.
        person = spm_unit.members
        max_weekly_benefit = person("tn_ccap_max_weekly_benefit", period)
        max_monthly_benefit = max_weekly_benefit * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        year = period.this_year
        # Children can qualify through age 18 under the special eligibility rules.
        is_child = person("is_child", year) | person("tn_ccap_eligible_child", period)
        in_care = is_child & (
            (person("childcare_hours_per_week", year) > 0)
            | (person("childcare_hours_per_day", year) > 0)
            | (person("childcare_attending_days_per_month", year) > 0)
            | (person("childcare_days_per_week", year) > 0)
        )

        # Children in care keep their own charges and split the other shares.
        child_expenses = person("pre_subsidy_childcare_expenses", period)
        children_in_care = spm_unit.sum(in_care)
        other_expenses = spm_unit.sum(where(in_care, 0, child_expenses))
        extra_share = spm_unit.project(other_expenses / max_(children_in_care, 1))
        allocated_expenses = where(in_care, child_expenses + extra_share, 0)
        child_expenses = where(
            spm_unit.project(children_in_care > 0), allocated_expenses, child_expenses
        )

        # Reimbursement is the lesser of the provider charge and the state rate,
        # less the parent copay.
        capped_expenses = spm_unit.sum(min_(child_expenses, max_monthly_benefit))
        return max_(capped_expenses - copay, 0)
