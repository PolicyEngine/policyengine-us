from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mo.dese.ccs.copay.mo_ccs_copay import (
    MAX_CHART_SIZE,
    raw_fee_tier,
)


class mo_ccs(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Missouri Child Care Subsidy benefit amount"
    definition_period = MONTH
    defined_for = "mo_ccs_eligible"
    reference = "https://www.law.cornell.edu/regulations/missouri/5-CSR-25-200-060"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mo.dese.ccs
        # Reimburse each child's days of care up to their provider charge.
        person = spm_unit.members
        daily_benefit = person("mo_ccs_maximum_daily_benefit", period)
        year = period.this_year
        # Attendance excludes payable absences and holidays. The model lacks
        # the authorized units and billed absences needed to include them.
        days = person("childcare_attending_days_per_month", year)
        bill_share = person("pre_subsidy_childcare_expenses", year)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        is_child = person("is_child", year)
        eligible_child = person("mo_ccs_eligible_child", period)
        in_care = (is_child | eligible_child) & (days > 0)
        count_in_care = spm_unit.sum(in_care)

        # Without a person input, Core calculates equal shares for all children.
        # With one, it fills missing charges in other families with zeros.
        simulation = person.simulation
        bill_holder = simulation.get_holder("pre_subsidy_childcare_expenses")
        has_input = year in bill_holder.get_input_periods(simulation.branch_name)
        itemized_bill = has_input & spm_unit.any(bill_share != 0)
        use_attendance = (
            p.payment_rules_in_effect
            & (unit_bill > 0)
            & ~itemized_bill
            & (count_in_care > 0)
        )
        attending_share = spm_unit.project(unit_bill / max_(count_in_care, 1)) * in_care
        monthly_bill_share = (
            where(spm_unit.project(use_attendance), attending_share, bill_share)
            / MONTHS_IN_YEAR
        )

        # Protective services waive the ordinary eligibility tests for that child.
        protective = (
            p.payment_rules_in_effect
            & eligible_child
            & person("mo_ccs_protective_services", period)
        )
        # mo_ccs_eligible already applies the asset test and its exemption
        # for applicants with a protective-services child (Manual sec. 4.8).
        ordinary_eligible = spm_unit("mo_ccs_income_eligible", period) & spm_unit(
            "mo_ccs_activity_eligible", period
        )
        covered = protective | (eligible_child & spm_unit.project(ordinary_eligible))
        reimbursable = (not p.payment_rules_in_effect) | (covered & (days > 0))
        capped_charge = min_(daily_benefit * days, monthly_bill_share)
        reimbursement = where(reimbursable, max_(capped_charge, 0), 0)
        protective_reimbursement = spm_unit.sum(where(protective, reimbursement, 0))
        ordinary_reimbursement = spm_unit.sum(where(protective, 0, reimbursement))
        copay = spm_unit("mo_ccs_copay", period)

        # Transitional Child Care families are funded at a reduced share of the
        # base rate remaining after the sliding fee is subtracted (5 CSR
        # 25-200.060(4)(C) Transitional Child Care and Manual 2010.045.00: DESE
        # funds the percentage "of the remaining state base rate"). Traditional
        # families are funded at the full rate, so the multiplier is 1 and the
        # order has no effect.
        adjusted_income = spm_unit("mo_ccs_adjusted_income", period)
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        fpl_ratio = where(monthly_fpg > 0, adjusted_income / monthly_fpg, 0)
        rates = p.transitional.funding_rate
        funding_rate = rates.calc(fpl_ratio)
        if period.start >= (2025, 10, 1):
            size = spm_unit("spm_unit_size", year)
            tier, _ = raw_fee_tier(spm_unit, period, parameters, size)
            # Tiers 0–7 are traditional and 8–10 are transitional levels 1–3.
            level = max_(tier - 7, 0)
            funding_rate = where(
                (size >= 1) & (size <= MAX_CHART_SIZE),
                np.asarray(rates.amounts)[level],
                funding_rate,
            )
        return protective_reimbursement + funding_rate * max_(
            ordinary_reimbursement - copay, 0
        )
