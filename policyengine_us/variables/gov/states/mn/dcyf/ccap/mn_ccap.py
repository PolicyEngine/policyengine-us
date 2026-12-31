from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
)


def _with_registration_fee(spm_unit, subsidy, period):
    # A registration payment applies only in the month it was entered
    # (Minnesota CCAP Policy Manual section 9.3.6).
    fee_name = "mn_ccap_registration_fee"
    registration_fee = spm_unit(fee_name, period)
    if has_input_for_period(spm_unit.simulation, fee_name, period):
        return subsidy + registration_fee
    return subsidy


class mn_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Minnesota CCAP benefit amount"
    definition_period = MONTH
    defined_for = "mn_ccap_eligible"
    reference = (
        # Minnesota CCAP Policy Manual section 9.9; Minn. Stat. 142E.17 subd. 1.
        "https://www.revisor.mn.gov/statutes/cite/142E.17",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        max_rate = person("mn_ccap_max_rate", period)
        if not parameters(
            period
        ).gov.states.mn.dcyf.ccap.certification_and_weekly_rules_in_effect:
            expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
            capped = min_(expenses, spm_unit.sum(max_rate))
            subsidy = max_(capped - spm_unit("mn_ccap_copay", period), 0)
            return _with_registration_fee(spm_unit, subsidy, period)
        charge = person("mn_ccap_childcare_charge", period)
        has_charge = charge >= 0
        capped_charges = spm_unit.sum(where(has_charge, min_(charge, max_rate), 0))

        # Apply any unassigned family expenses only against the caps of
        # children whose charges were not reported separately.
        annual_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period.this_year
        )
        monthly_budget = annual_expenses / MONTHS_IN_YEAR
        # Itemized bills are part of the annual expense. Preserve the
        # monthly split where possible. Where a bill exceeds its month's
        # share, reduce the other months' unused shares proportionally.
        # The annual expense also holds the cost of a sibling's care
        # elsewhere. Yearly costs entered by child show it. With only a
        # total, a sibling with days or hours of care can have a part of it.
        # Core stores 0 weekly hours once somebody else's are entered.
        costs = person("pre_subsidy_childcare_expenses", period.this_year)
        itemizes = itemizes_childcare_charges(spm_unit, period.this_year)
        schedule = [
            "childcare_hours_per_week",
            "childcare_days_per_week",
            "childcare_hours_per_day",
            "childcare_attending_days_per_month",
        ]
        has_schedule = add(person, period.this_year, schedule) > 0
        total_charges = 0
        total_unused = 0
        unused = 0
        for month in period.this_year.get_subperiods(MONTH):
            bills = person("mn_ccap_childcare_charge", month)
            charges = spm_unit.sum(max_(bills, 0))
            total_charges += charges
            # A zero rate alone can mean missing hours. Exclude only a
            # child with all three no-care entries for this provider month.
            eligible = person("mn_ccap_eligible_child", month)
            outside_care = person("mn_ccap_max_rate", month) == 0
            for name in (
                "mn_ccap_provider_attending_days_per_month",
                "mn_ccap_provider_hours_per_week",
                "mn_ccap_provider_hours_per_day",
            ):
                outside_care &= reported(person, name, month) & (
                    person(name, month) == 0
                )
            # If everyone is outside care, all eligible children still
            # need explicit bills to settle the month. A zero bill counts.
            needs_bill = eligible & ~outside_care
            missing_bill = bills < 0
            pays_elsewhere = where(
                itemizes,
                annual_expenses - spm_unit.sum(needs_bill * costs) > 0.5,
                spm_unit.any(eligible & outside_care & has_schedule),
            )
            fully_billed = (
                spm_unit.any(eligible) & ~spm_unit.any(eligible & missing_bill)
            ) | (
                spm_unit.any(needs_bill)
                & ~spm_unit.any(needs_bill & missing_bill)
                & ~pays_elsewhere
            )
            share = where(fully_billed, 0, max_(monthly_budget - charges, 0))
            total_unused += share
            if month == period:
                unused = share
        remaining = max_(annual_expenses - total_charges, 0)
        unassigned_expenses = (
            unused * remaining / where(total_unused > 0, total_unused, 1)
        )
        unassigned_caps = spm_unit.sum(where(has_charge, 0, max_rate))
        capped_expenses = capped_charges + min_(unassigned_expenses, unassigned_caps)
        copay = spm_unit("mn_ccap_copay", period)
        subsidy = max_(capped_expenses - copay, 0)
        return _with_registration_fee(spm_unit, subsidy, period)
