from policyengine_us.model_api import *


class wy_ccap_daily_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Wyoming CCAP daily benefit per child"
    definition_period = MONTH
    defined_for = "wy_ccap_eligible_child"
    reference = (
        "https://rules.wyo.gov/DownloadFile.aspx?source_id=24638&source_type_id=81&doc_type_id=110&include_meta_data=Y&file_type=pdf&filename=24638.pdf&token=189087205215053222164006221008072207044097222254",  # Wyo. Admin. Rules, DFS, Child Care - Purchase of Service, Ch. 1 §9(c), eff. 05/07/2025 (PDF p. 23)
        "https://dfs.wyo.gov/about/policy-manuals/child-care-subsidy-policy-manual/",  # Wyoming DFS Child Care Subsidy Policy Manual §1101.M–N (PDF p. 2)
    )

    def formula(person, period, parameters):
        max_rate = person("wy_ccap_max_rate", period)
        monthly_expense = person("pre_subsidy_childcare_expenses", period)
        care_days = person("childcare_attending_days_per_month", period.this_year)
        return _daily_benefit(max_rate, monthly_expense, care_days)

    def formula_2025_05_07(person, period, parameters):
        max_rate = person("wy_ccap_max_rate", period)
        monthly_expense = person("pre_subsidy_childcare_expenses", period)
        care_days = person("childcare_attending_days_per_month", period.this_year)
        is_child = person("is_child", period.this_year)
        attends = is_child & (care_days > 0)
        spm_unit = person.spm_unit

        # Allocate nonattending children's shares to all children in care.
        # Use their existing shares as weights, or divide evenly if all are zero.
        unused_expense = spm_unit.sum(where(is_child & ~attends, monthly_expense, 0))
        attending_expense = where(attends, monthly_expense, 0)
        total_attending_expense = spm_unit.sum(attending_expense)
        allocation_share = np.divide(
            attending_expense,
            total_attending_expense,
            out=attends / max_(spm_unit.sum(attends), 1),
            where=total_attending_expense != 0,
        )
        allocated_expense = monthly_expense + unused_expense * allocation_share
        return _daily_benefit(max_rate, allocated_expense, care_days)


def _daily_benefit(max_rate, monthly_expense, care_days):
    # Manual §1101.M caps payment at the actual charge, the statewide limit,
    # and the provider's DFS rate. Table I supplies the statewide limit.
    daily_charge = np.divide(
        monthly_expense,
        care_days,
        out=np.zeros_like(monthly_expense, dtype=float),
        where=care_days > 0,
    )
    return max_(min_(max_rate, daily_charge), 0)
