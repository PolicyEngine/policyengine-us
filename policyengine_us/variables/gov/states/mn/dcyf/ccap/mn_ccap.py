from policyengine_us.model_api import *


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
            return subsidy + spm_unit("mn_ccap_registration_fee", period)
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
        total_charges = 0
        total_unused = 0
        for month in period.this_year.get_subperiods(MONTH):
            charges = spm_unit.sum(max_(person("mn_ccap_childcare_charge", month), 0))
            total_charges += charges
            total_unused += max_(monthly_budget - charges, 0)
        remaining = max_(annual_expenses - total_charges, 0)
        unused = max_(monthly_budget - spm_unit.sum(max_(charge, 0)), 0)
        unassigned_expenses = (
            unused * remaining / where(total_unused > 0, total_unused, 1)
        )
        unassigned_caps = spm_unit.sum(where(has_charge, 0, max_rate))
        capped_expenses = capped_charges + min_(unassigned_expenses, unassigned_caps)
        copay = spm_unit("mn_ccap_copay", period)
        subsidy = max_(capped_expenses - copay, 0)
        # The program also pays the provider's registration fee on the family's
        # behalf, where charged (optional input, default $0).
        registration_fee = spm_unit("mn_ccap_registration_fee", period)
        return subsidy + registration_fee
