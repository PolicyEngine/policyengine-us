from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.ccap.eligibility.wy_ccap_separate_idle_parent import (
    payable_days,
)


class wy_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Wyoming Child Care, Purchase of Service benefit amount"
    definition_period = MONTH
    defined_for = "wy_ccap_eligible"
    reference = (
        "https://rules.wyo.gov/DownloadFile.aspx?source_id=24638&source_type_id=81&doc_type_id=110&include_meta_data=Y&file_type=pdf&filename=24638.pdf&token=189087205215053222164006221008072207044097222254",  # Wyo. Admin. Rules, DFS, Child Care - Purchase of Service, Ch. 1 §9(c), eff. 05/07/2025 (PDF p. 23)
        "https://dfs.wyo.gov/about/policy-manuals/child-care-subsidy-policy-manual/",  # Wyoming DFS Child Care Subsidy Policy Manual §1101.M (PDF p. 2)
    )

    def formula(spm_unit, period, parameters):
        # Rules Ch. 1 §9(c) / Manual §1101.M: DFS pays the lowest of the
        # provider's actual charge, the statewide maximum limit, and the
        # provider's DFS rate for each authorized day of care, summed across
        # eligible children, minus the family copayment, floored at zero.
        # The 16-hour-per-day care cap (§9(h)), the deduction for child care
        # paid from another source (§9(k)), and the family-rate cap when a
        # provider charges one rate for several children (Manual §1101.N.3)
        # are not modeled.
        person = spm_unit.members
        daily_benefit = person("wy_ccap_daily_benefit", period)
        care_days = payable_days(person, period)
        total_reimbursement = spm_unit.sum(daily_benefit * care_days)
        copay = spm_unit("wy_ccap_copay", period)
        return max_(total_reimbursement - copay, 0)
