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
        "https://apps.azsos.gov/public_services/Title_06/6-12.pdf#page=34",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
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

        a1 = spm_unit("az_tanf_max_benefit_standard", period)
        p = parameters(period).gov.states.az.hhs.tanf.payment_standard
        size = spm_unit("az_tanf_assistance_unit_size", period.this_year)
        monthly_fpg_baseline = spm_unit("az_tanf_fpg_baseline", period)
        calculated_a2 = p.rate * monthly_fpg_baseline * (1 - p.reduction)
        in_table = (size > 0) & (size <= len(p.a2.thresholds))
        a2 = where(in_table, p.a2.calc(size), calculated_a2)
        applicants = spm_unit.members("az_tanf_child_only_applicant", period.this_year)
        child_only = spm_unit.any(applicants)
        return where(has_shelter_costs | child_only, a1, a2)
