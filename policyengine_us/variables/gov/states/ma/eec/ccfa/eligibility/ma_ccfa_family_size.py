from policyengine_us.model_api import *


class ma_ccfa_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.MA
    label = (
        "Family size for Massachusetts Child Care Financial Assistance income limits"
    )
    documentation = (
        "606 CMR 10.02 includes parents or caregivers, their dependent children "
        "and dependent relatives. Use recorded parents across tax units and "
        "treat the head and spouse claiming a child as caregivers. Tax "
        "dependency and relationship to the filer approximate family support "
        "and kinship. A shared tax unit cannot distinguish an inferred spouse "
        "from an unrelated adult without explicit roles."
    )
    # PDF pages 4-5
    reference = "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        parent = person("is_parent", period)
        dependent = person("is_tax_unit_dependent", period)
        child = dependent & person("is_child", period)
        claims_child = person.tax_unit.any(child)
        caregiver = claims_child & person("is_tax_unit_head_or_spouse", period)
        family_unit = claims_child | person.tax_unit.any(parent)
        relative = dependent & person("is_related_to_head_or_spouse", period)
        size = spm_unit.sum(parent | caregiver | child | (family_unit & relative))

        # Aggregate inputs may provide only one person and a reported size.
        return where(
            spm_unit.nb_persons() == 1, spm_unit("spm_unit_size", period), size
        )
