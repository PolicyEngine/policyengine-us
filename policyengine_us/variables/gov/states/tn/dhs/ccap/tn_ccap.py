from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)
from policyengine_us.variables.household.expense.childcare.shares_childcare_bill import (
    older_child_shares_bill,
)


def assigned_paid_care(person, year):
    """An explicit yes establishes care unless the child has a reported $0 charge."""
    sharing = "shares_childcare_bill"
    entered = reported(person, sharing, year)
    if not entered.any():
        return entered
    free = reports_childcare_charge(person, year) & (
        person("pre_subsidy_childcare_expenses", year) == 0
    )
    return entered & person(sharing, year) & ~free


class tn_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Tennessee CCAP benefit amount"
    definition_period = MONTH
    defined_for = "tn_ccap_eligible"
    documentation = (
        "Each child's pre_subsidy_childcare_expenses takes priority. For a "
        "shared bill, shares_childcare_bill answers decide who takes a share. "
        "Children without an answer share equally if they have hours or days "
        "of care. A yes also means care, at the full-time rate if hours are "
        "blank. Without a yes, blank hours and days mean no care. Do not "
        "enter a yes for a child staying home. An 18-year-old needs a parent "
        "or caretaker at home even with a yes or an individual charge. "
        "A $0 charge or a no "
        "marks free care. If the answers leave nobody, use the care schedules "
        "again, still excluding children with a $0 charge. Enter each child's "
        "own pre_subsidy_childcare_expenses when prices differ or a child in "
        "care is too old for the program."
    )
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

        # 45 CFR 98.20(a)(3) requires a parent or caretaker at home.
        # A spouse alone does not qualify. Explicit assignments below stand.
        at_eighteen = in_care & (person("age", year) == 18)
        if at_eighteen.any():
            in_care = in_care & (
                ~at_eighteen | older_child_shares_bill(person, year, parameters)
            )

        # Itemized provider charges take precedence over a family total.
        # A reported zero means free care and takes no share of a pooled bill.
        itemized = itemizes_childcare_charges(spm_unit, year)
        unpriced = ~reports_childcare_charge(person, year)
        shares_bill = in_care & unpriced
        sharing = "shares_childcare_bill"
        entered = reported(person, sharing, year)
        if entered.any():
            # Core fills omitted answers with False. Keep each person's
            # schedule unless they answered, and fall back by family if
            # the answers leave nobody to pay for.
            assigned = where(entered, person(sharing, year), in_care) & unpriced
            shares_bill = where(
                spm_unit.project(spm_unit.any(assigned)), assigned, shares_bill
            )
        count = spm_unit.sum(shares_bill)
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        # Split the original bill directly so eligible 18-year-olds share
        # equally with minors. Without a schedule, keep the usual charges.
        split_bill = (bill > 0) & ~itemized & (count > 0)
        per_child = bill / max_(count, 1)
        child_expenses = (
            where(
                spm_unit.project(split_bill),
                spm_unit.project(per_child) * shares_bill,
                person("pre_subsidy_childcare_expenses", year),
            )
            / MONTHS_IN_YEAR
        )

        # Reimbursement is the lesser of the provider charge and the state rate,
        # less the parent copay.
        capped_expenses = spm_unit.sum(min_(child_expenses, max_monthly_benefit))
        return max_(capped_expenses - copay, 0)
