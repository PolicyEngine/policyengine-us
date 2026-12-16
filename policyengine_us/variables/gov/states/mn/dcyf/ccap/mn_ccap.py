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
        charge = person("mn_ccap_childcare_charge", period)
        has_charge = charge >= 0
        capped_charges = spm_unit.sum(where(has_charge, min_(charge, max_rate), 0))

        # Apply any unassigned family expenses only against the caps of
        # children whose charges were not reported separately.
        family_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        unassigned_expenses = max_(
            family_expenses - spm_unit.sum(where(has_charge, charge, 0)), 0
        )
        unassigned_caps = spm_unit.sum(where(has_charge, 0, max_rate))
        capped_expenses = capped_charges + min_(unassigned_expenses, unassigned_caps)
        copay = spm_unit("mn_ccap_copay", period)
        subsidy = max_(capped_expenses - copay, 0)
        # The program also pays the provider's registration fee on the family's
        # behalf, where charged (optional input, default $0).
        registration_fee = spm_unit("mn_ccap_registration_fee", period)
        return subsidy + registration_fee
