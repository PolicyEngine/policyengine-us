from policyengine_us.model_api import *


class hud_utility_reimbursement(Variable):
    value_type = float
    entity = SPMUnit
    label = "HUD utility reimbursement"
    unit = USD
    documentation = (
        "Annual utility reimbursement paid to an assisted family for "
        "tenant-paid utilities. In public housing (income-based rent) it is "
        "the excess of the utility allowance over the total tenant payment; "
        "in the voucher program it is the excess of the housing assistance "
        "payment over the rent to owner."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-24/subtitle-A/part-5/subpart-F/subject-group-ECFR4d4ba2baf04a1b7/section-5.632",
        "https://www.ecfr.gov/current/title-24/subtitle-B/chapter-IX/part-982/subpart-K/section-982.514",
    )

    def formula(spm_unit, period, parameters):
        in_public_housing = spm_unit.household("is_in_public_housing", period)
        receives_voucher = spm_unit("receives_housing_assistance", period)
        # 24 CFR 5.632(b)(1): "The responsible entity pays a utility
        # reimbursement if the utility allowance (for tenant-paid utilities)
        # exceeds the amount of the total tenant payment."
        utility_allowance = spm_unit.household("hud_utility_allowance", period)
        ttp = spm_unit("hud_ttp", period)
        public_housing_reimbursement = max_(0, utility_allowance - ttp)
        # 24 CFR 982.514(b): "If the housing assistance payment exceeds the
        # rent to owner, the PHA may pay the balance of the housing assistance
        # payment ('utility reimbursement')" to the family or the supplier.
        hap = spm_unit("hud_hap", period)
        rent_to_owner = add(spm_unit, period, ["pre_subsidy_rent"])
        voucher_reimbursement = max_(0, hap - rent_to_owner)
        return select(
            [in_public_housing, receives_voucher],
            [public_housing_reimbursement, voucher_reimbursement],
            default=0,
        )
