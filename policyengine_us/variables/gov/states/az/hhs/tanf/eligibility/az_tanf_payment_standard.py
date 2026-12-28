from policyengine_us.model_api import *


class az_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.azleg.gov/ars/46/00207-01.htm",
        "https://www.azleg.gov/ars/46/00207.htm",
    )
    defined_for = StateCode.AZ

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractional dollars until the final grant is floored.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        annual = spm_unit("az_tanf_fpg_baseline", period.this_year).astype(np.float64)
        p = parameters(period).gov.states.az.hhs.tanf.payment_standard

        # Base payment standard (A1) per A.R.S. § 46-207.01
        excluded = spm_unit("az_tanf_immigration_excluded_members", period)
        size = spm_unit("spm_unit_size", period.this_year)
        children = spm_unit.sum(
            spm_unit.members("az_tanf_child_only_payment_member", period)
        )
        # Marked children already meet the immigration test. Do not remove
        # a nonapplying, immigration-ineligible relative twice.
        excluded = where(children > 0, size - children, excluded)
        state_group = spm_unit.household("state_group_str", period.this_year)
        additional_person = parameters("1992-01-01").gov.hhs.fpg.additional_person
        excluded_needs = additional_person[state_group] * min_(excluded, size - 1)
        base_standard = p.rate * (annual - excluded_needs) / MONTHS_IN_YEAR

        # A2 = A1 reduced by 37% for those without shelter costs per A.R.S. § 46-207
        # Uses pre-subsidy rent to avoid circular dependency:
        # tanf -> az_tanf -> housing_cost -> rent -> housing_assistance
        # -> hud_annual_income -> tanf
        pre_subsidy_rent = add(spm_unit, period, ["pre_subsidy_rent"])
        other_housing = add(
            spm_unit,
            period,
            [
                "real_estate_taxes",
                "homeowners_association_fees",
                "mortgage_payments",
                "homeowners_insurance",
            ],
        )
        has_shelter_costs = (pre_subsidy_rent + other_housing) > 0

        reduced_standard = base_standard * (1 - p.reduction)

        # R6-12-705(A)(4)-(5) gives child-only units A1 regardless of rent.
        full = has_shelter_costs | (
            (children > 0) & getattr(p, "full_child_only", False)
        )
        return where(full, base_standard, reduced_standard)
