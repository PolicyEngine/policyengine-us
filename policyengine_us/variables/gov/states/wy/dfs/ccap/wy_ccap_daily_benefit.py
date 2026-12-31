from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)


class wy_ccap_daily_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Wyoming CCAP daily benefit per child"
    definition_period = MONTH
    defined_for = "wy_ccap_eligible_child"
    documentation = (
        "Enter care days for every child in care. Individual charges in "
        "pre_subsidy_childcare_expenses take priority, followed by "
        "shares_childcare_bill entries. Otherwise children with care days "
        "share the family bill equally. Enter each child's own charge if "
        "prices differ or a child in care is too old for the program."
    )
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
        year = period.this_year
        care_days = person("childcare_attending_days_per_month", year)
        attends = person("is_child", year) & (care_days > 0)
        spm_unit = person.spm_unit

        # A yes assigns the bill. With only no entries, exclude those people.
        # Core also fills omitted answers with False in other families.
        sharing = "shares_childcare_bill"
        entered = reported(person, sharing, year)
        assigned = entered & person(sharing, year)
        sharers = where(spm_unit.any(assigned), assigned, attends & ~entered)
        sharers = sharers & ~reports_childcare_charge(person, year)
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        share = bill / max_(spm_unit.sum(sharers), 1)
        annual_expense = where(
            itemizes_childcare_charges(spm_unit, year),
            person("pre_subsidy_childcare_expenses", year),
            share * sharers,
        )
        monthly_expense = annual_expense / MONTHS_IN_YEAR

        # Only a covered child's charge with omitted days (-0.0) can move.
        # Keep the original weights, including the equal split at zero.
        missing_days = np.signbit(care_days) & (care_days == 0)
        redistribute = missing_days & person("wy_ccap_eligible_child", period)
        unused_expense = spm_unit.sum(where(redistribute, max_(monthly_expense, 0), 0))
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
