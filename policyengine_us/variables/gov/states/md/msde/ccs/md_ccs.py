from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_weekly_copay import (
    annual_copay_limit,
)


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
        # Keep explicit bills (including zero) and share only the balance
        # among children in care without an itemized charge.
        child = in_care & (person("is_child", year) | eligible)
        family_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        missing = child
        annual_expenses = np.zeros_like(child, dtype=float)
        if has_input_for_period(
            spm_unit.simulation, "pre_subsidy_childcare_expenses", year
        ):
            bills, supplied = reported_amount(
                person, "pre_subsidy_childcare_expenses", year
            )
            annual_expenses = where(child & supplied, max_(bills, 0), 0)
            missing = child & ~supplied
        balance = max_(family_expenses - spm_unit.sum(annual_expenses), 0)
        share = balance / max_(spm_unit.sum(missing), 1)
        annual_expenses += spm_unit.project(share) * missing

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
        # A year of 21.69-day months contains slightly more than 52 weeks.
        # Cap the monthly schedule directly, honoring final weekly overrides.
        limit = annual_copay_limit(spm_unit, period, parameters)
        monthly_copay = min_(scheduled_total * weeks_per_month, limit / MONTHS_IN_YEAR)
        if has_input_for_period(spm_unit.simulation, "md_ccs_weekly_copay", period):
            weekly, supplied = reported_amount(spm_unit, "md_ccs_weekly_copay", period)
            monthly_copay = where(supplied, weekly * weeks_per_month, monthly_copay)
        copay_scale = monthly_copay / where(scheduled_total > 0, scheduled_total, 1)
        child_copay = scheduled_copay * spm_unit.project(copay_scale)

        payment = max_(capped_charge - child_copay, 0)
        return spm_unit.sum(where(eligible & in_care, payment, 0))
