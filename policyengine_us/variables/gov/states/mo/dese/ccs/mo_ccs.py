from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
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
        # A child entered as off the bill, or with a charge of $0, takes no share of
        # it, as long as another child in care is left. A blank entry stays on the
        # bill. Core fills blank entries with False once anybody enters one.
        entered = reported(person, "shares_childcare_bill", year)
        marked_off = entered & ~person("shares_childcare_bill", year)
        off_bill = in_care & (marked_off | reports_childcare_charge(person, year))
        bill_has_child = spm_unit.any(in_care & ~off_bill)
        in_care = in_care & ~(off_bill & spm_unit.project(bill_has_child))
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
        funding_rate = spm_unit("mo_ccs_funding_rate", period)
        return protective_reimbursement + funding_rate * max_(
            ordinary_reimbursement - copay, 0
        )
