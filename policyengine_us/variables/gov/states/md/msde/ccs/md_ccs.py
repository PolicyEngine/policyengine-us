from policyengine_us.model_api import *


class md_ccs(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Maryland Child Care Scholarship (CCS) benefit amount"
    definition_period = MONTH
    defined_for = "md_ccs_eligible"
    reference = "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.11"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        eligible = person("md_ccs_eligible_child", period)
        provider = person("md_ccs_provider_type", period)
        in_care = provider != provider.possible_values.NONE
        reported_expenses = person("pre_subsidy_childcare_expenses", year)
        expense_holder = person.get_holder("pre_subsidy_childcare_expenses")
        expenses_supplied = year in expense_holder.get_input_periods(
            spm_unit.simulation.branch_name
        )
        # Omitted person inputs are zero when other families report bills.
        has_reported_expenses = expenses_supplied & spm_unit.any(reported_expenses != 0)

        # Split unitemized bills across children in care, including older
        # children who qualify for CCS. An omitted provider defaults to a center.
        family_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        child = in_care & (person("is_child", year) | eligible)
        child_count = spm_unit.sum(child)
        expenses_per_child = family_expenses / max_(child_count, 1)
        annual_expenses = where(
            spm_unit.project(has_reported_expenses),
            reported_expenses,
            spm_unit.project(expenses_per_child) * child,
        )
        # Compare all three limits monthly. The five-day week converts weekly
        # rates and copays, while twelve months of actual charges equal the bill.
        p = parameters(period).gov.states.md.msde.ccs.payment
        weeks_per_month = p.days_per_month / 5
        provider_rate = person("md_ccs_payment_rate", period)
        market_rate = person("md_ccs_local_market_rate", period)
        market_rate = where(market_rate < 0, provider_rate, market_rate)
        capped_charge = min_(
            annual_expenses / MONTHS_IN_YEAR,
            min_(provider_rate, market_rate) * weeks_per_month,
        )

        # Preserve each child's share when the family cap reduces the copay.
        scheduled_copay = person("md_ccs_scheduled_weekly_copay", period)
        scheduled_total = spm_unit.sum(scheduled_copay)
        family_copay = spm_unit("md_ccs_weekly_copay", period)
        copay_scale = family_copay / where(scheduled_total > 0, scheduled_total, 1)
        child_copay = scheduled_copay * spm_unit.project(copay_scale)

        payment = max_(capped_charge - child_copay * weeks_per_month, 0)
        return spm_unit.sum(where(eligible & in_care, payment, 0))
