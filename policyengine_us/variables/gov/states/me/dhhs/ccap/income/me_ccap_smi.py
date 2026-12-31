from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def family_size(spm_unit, period):
    member = spm_unit.members("me_ccap_family_member", period)
    separate = spm_unit.any(spm_unit.members("me_ccap_ward_charge", period) > 0)
    combined = where(
        spm_unit.any(~member),
        spm_unit.sum(member),
        spm_unit("spm_unit_size", period.this_year),
    )

    return where(separate, 1, combined)


class me_ccap_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine CCAP State Median Income for family size"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf#page=12"

    # Preserve both calculated SMI and caller-supplied fractional cents.
    dtype = np.float64

    def formula(spm_unit, period, parameters):
        year = period.start.year
        month = period.start.month
        if month >= 10:
            instant_str = f"{year}-10-01"
        else:
            instant_str = f"{year - 1}-10-01"
        size = family_size(spm_unit, period)
        state = spm_unit.household("state_code_str", period.this_year)
        return smi(size, state, instant_str, parameters) / MONTHS_IN_YEAR
