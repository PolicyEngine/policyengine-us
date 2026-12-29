from policyengine_us.model_api import max_


def nc_scca_payment_after_fee(spm_unit, period, amount):
    person = spm_unit.members
    covered = person("nc_scca_child_care_covered", period)
    fee_waived = person("nc_scca_child_fee_waived", period)
    eligible_amount = amount * covered
    waived = spm_unit.sum(eligible_amount * fee_waived)
    fee_bearing = spm_unit.sum(eligible_amount * ~fee_waived)
    fee = spm_unit("nc_scca_parent_fee", period)
    return waived + max_(fee_bearing - fee, 0)
