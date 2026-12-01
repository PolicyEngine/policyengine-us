from policyengine_us.model_api import *


class id_iccp(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Idaho Child Care Program benefit amount"
    defined_for = "id_iccp_eligible"
    reference = "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=15"

    def formula(spm_unit, period, parameters):
        maximum_monthly_benefit = add(
            spm_unit, period, ["id_iccp_maximum_monthly_benefit"]
        )
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_benefit)
        return max_(capped_expenses - spm_unit("id_iccp_copay", period), 0)

    def formula_2022_03_17(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        eligible_child = person("id_iccp_eligible_child", period)
        is_child = person("is_child", year)
        has_care_hours = (is_child | eligible_child) & (
            person("childcare_hours_per_week", year) > 0
        )
        attending_count = spm_unit.sum(has_care_hours)
        unit_has_care_hours = spm_unit.project(attending_count > 0)

        annual_bill = person("pre_subsidy_childcare_expenses", year)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        child_count = spm_unit.sum(is_child)
        # Use the standard split to identify a unit-level bill. When two
        # children with care hours share it, each gets half before the cap.
        default_share = spm_unit.project(unit_bill / max_(child_count, 1)) * is_child
        has_individual_bills = spm_unit.any(
            annual_bill != default_share.astype(annual_bill.dtype)
        )
        shared_bill = spm_unit.project((unit_bill > 0) & ~has_individual_bills)
        annual_bill = where(
            shared_bill & unit_has_care_hours,
            spm_unit.project(unit_bill / max_(attending_count, 1)),
            annual_bill,
        )

        # IDAPA 16.06.12.502.01 caps each eligible child's payment.
        covered_child = eligible_child & (~unit_has_care_hours | has_care_hours)
        rate = person("id_iccp_maximum_monthly_benefit", period)
        capped_expenses = spm_unit.sum(
            where(covered_child, min_(annual_bill / MONTHS_IN_YEAR, rate), 0)
        )
        return max_(capped_expenses - spm_unit("id_iccp_copay", period), 0)
