from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class vt_ccfap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_eligible"
    label = "Vermont Child Care Financial Assistance Program benefit"
    reference = (
        # PDF page 13 covers actual attendance and page 17 the family's remaining fee.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=17",
        # PDF pages 1, 6 and 11 cover the effective date, coded days and
        # payment for weeks of submitted attendance.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=1",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=6",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=11",
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        "https://legislature.vermont.gov/statutes/section/33/035/03514",
    )

    def formula(spm_unit, period, parameters):
        # From 2023-12-17 payment is based on the state rate regardless of the
        # provider's charges. Before then, Vermont paid the lesser of the state
        # rate and the provider's rate, and the family's bill stands in for that.
        # With no bill the charge is unknown, so nothing caps the state rate. The
        # model reads parameters at the start of each month, so all of December
        # 2023 falls under the earlier rule.
        # Source: CCFAP Understanding Payments (Q3 and "Jane Smith" example)
        # https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf
        # Section V pays from the first through the last week of submitted
        # attendance under the revision issued June 28, 2024 and effective
        # June 30, 2024. The 2009 rule uses the first and last days of actual
        # attendance. Use positive child care hours to estimate attendance
        # when a child young enough for the program has them, and count a
        # sibling without hours who has a positive charge of their own. Hours
        # cannot capture payable coded days on an active certificate. Use
        # positive bill shares when no such child has positive hours.
        p = parameters(period).gov.states.vt.dcf.ccfap
        person = spm_unit.members
        year = period.this_year
        eligible_child = person("vt_ccfap_eligible_child", period)
        is_child = person("is_child", year)
        hours = person("childcare_hours_per_week", year)
        child_has_hours = (hours > 0) & (is_child | eligible_child)
        # Hours on anyone too old for the program, such as a parent under 18,
        # say nothing about which covered child attends.
        young_enough = (person("age", year) < p.age_threshold.base) | eligible_child
        unit_has_hours = spm_unit.project(spm_unit.any(child_has_hours & young_enough))

        # When any family itemizes, Core fills omitted charges with -0.0, and a
        # reported 0 means free care. Only a positive charge in this unit
        # displaces its pooled bill, and a child in free care takes no share.
        charges = person("pre_subsidy_childcare_expenses", year)
        reports_charge = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        ) & ~np.signbit(charges)
        own_charge = reports_charge & (charges > 0)
        itemizes = spm_unit.any(own_charge)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        split_bill = (unit_bill > 0) & ~itemizes
        shares_bill = where(unit_has_hours, child_has_hours, is_child) & ~reports_charge
        per_child = unit_bill / max_(spm_unit.sum(shares_bill), 1)
        annual_bill = where(
            spm_unit.project(split_bill),
            spm_unit.project(per_child) * shares_bill,
            charges,
        )
        in_care = where(unit_has_hours, child_has_hours | own_charge, annual_bill > 0)
        state_rate = person("vt_ccfap_state_rate", period)
        charge_unknown = (annual_bill == 0) & ~reports_charge
        weekly_rate = where(
            p.rates.pays_above_provider_charge | charge_unknown,
            state_rate,
            min_(state_rate, annual_bill / WEEKS_IN_YEAR),
        )
        total_weekly_rate = spm_unit.sum(weekly_rate * eligible_child * in_care)
        monthly_rate = total_weekly_rate * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        family_share = spm_unit("vt_ccfap_family_share", period)
        return max_(monthly_rate - family_share, 0)
