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
        # PDF pages 13, 17
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        # PDF pages 1, 6, 11
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/Act76/Memo-Act-76-CCFAP-Rule-Revision.pdf#page=1",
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
        # when a child in the unit has them. Hours cannot capture payable
        # coded days on an active certificate. Use positive bill shares
        # when no child has positive hours.
        p = parameters(period).gov.states.vt.dcf.ccfap.rates
        person = spm_unit.members
        year = period.this_year
        eligible_child = person("vt_ccfap_eligible_child", period)
        is_child = person("is_child", year)
        bill_share = person("pre_subsidy_childcare_expenses", year)
        hours = person("childcare_hours_per_week", year)
        child_has_hours = (hours > 0) & (is_child | eligible_child)
        count_with_hours = spm_unit.sum(child_has_hours)
        unit_has_hours = spm_unit.project(count_with_hours > 0)
        in_care = where(unit_has_hours, child_has_hours, bill_share > 0)

        # For the historical cap, preserve supplied person charges. Divide a
        # pooled bill among children with hours, including eligible 18-year-olds.
        annual_bill = bill_share
        if not p.pays_above_provider_charge and not has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        ):
            unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
            bill_per_attendee = spm_unit.project(unit_bill / max_(count_with_hours, 1))
            annual_bill = where(
                spm_unit.project(unit_bill > 0) & unit_has_hours,
                bill_per_attendee,
                bill_share,
            )
        state_rate = person("vt_ccfap_state_rate", period)
        weekly_rate = where(
            p.pays_above_provider_charge | (annual_bill == 0),
            state_rate,
            min_(state_rate, annual_bill / WEEKS_IN_YEAR),
        )
        total_weekly_rate = spm_unit.sum(weekly_rate * eligible_child * in_care)
        monthly_rate = total_weekly_rate * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        family_share = spm_unit("vt_ccfap_family_share", period)
        return max_(monthly_rate - family_share, 0)
