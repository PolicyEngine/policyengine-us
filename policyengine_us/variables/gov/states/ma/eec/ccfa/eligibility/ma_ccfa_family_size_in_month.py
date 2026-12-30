from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.eligibility.ma_ccfa_family_size import (
    family_size,
)


class ma_ccfa_family_size_in_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.MA
    label = "Family size for Massachusetts Child Care Financial Assistance this month"
    documentation = (
        "The yearly ma_ccfa_family_size, unless the family's parents this month "
        "aren't those of the yearly ma_ccfa_is_parent."
    )
    # PDF pages 4-5
    reference = "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        parent = person("ma_ccfa_is_parent_in_month", period)
        changed = spm_unit.any(parent != person("ma_ccfa_is_parent", year))
        return where(
            changed,
            family_size(spm_unit, year, parent),
            spm_unit("ma_ccfa_family_size", year),
        )
