from policyengine_us.model_api import *


class md_ccs(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Maryland Child Care Scholarship (CCS) benefit amount"
    definition_period = MONTH
    defined_for = "md_ccs_eligible"
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.11",
        "https://earlychildhood.marylandpublicschools.org/families/child-care-scholarship-program/child-care-scholarship-rates",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        eligible = person("md_ccs_eligible_child", period)
        reported_expenses = person("pre_subsidy_childcare_expenses", year)
        expense_holder = person.get_holder("pre_subsidy_childcare_expenses")
        expenses_supplied = year in expense_holder.get_input_periods(
            spm_unit.simulation.branch_name
        )
        # Omitted person inputs are zero when other families report bills.
        has_reported_expenses = expenses_supplied & spm_unit.any(reported_expenses != 0)

        # Divide an unitemized family bill evenly across children, including
        # older children who qualify for CCS.
        family_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        child = person("is_child", year) | eligible
        child_count = spm_unit.sum(child)
        expenses_per_child = family_expenses / max_(child_count, 1)
        annual_expenses = where(
            spm_unit.project(has_reported_expenses),
            reported_expenses,
            spm_unit.project(expenses_per_child) * child,
        )
        weekly_expenses = annual_expenses / WEEKS_IN_YEAR

        provider_rate = person("md_ccs_payment_rate", period)
        market_rate = person("md_ccs_local_market_rate", period)
        capped_charge = min_(weekly_expenses, min_(provider_rate, market_rate))

        # Preserve each child's share when the family cap reduces the copay.
        scheduled_copay = person("md_ccs_scheduled_weekly_copay", period)
        scheduled_total = spm_unit.sum(scheduled_copay)
        family_copay = spm_unit("md_ccs_weekly_copay", period)
        copay_scale = family_copay / where(scheduled_total > 0, scheduled_total, 1)
        child_copay = scheduled_copay * spm_unit.project(copay_scale)

        weekly_payment = spm_unit.sum(
            where(eligible, max_(capped_charge - child_copay, 0), 0)
        )
        days_per_month = parameters(
            period
        ).gov.states.md.msde.ccs.payment.days_per_month
        # Convert the weekly payment using a five-day care week.
        return weekly_payment * (days_per_month / 5)
