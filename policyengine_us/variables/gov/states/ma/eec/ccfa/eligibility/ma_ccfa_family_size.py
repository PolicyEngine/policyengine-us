from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)


def family_size(spm_unit, year, parent):
    """The family's size with ``parent`` as its parents, unless a size is entered."""
    person = spm_unit.members
    dependent = person("is_tax_unit_dependent", year)
    child = dependent & person("is_child", year)
    claims_child = person.tax_unit.any(child)
    family_unit = claims_child | person.tax_unit.any(parent)
    relative = dependent & person("is_related_to_head_or_spouse", year)
    size = spm_unit.sum(parent | child | (family_unit & relative))

    entered, supplied = reported_amount(spm_unit, "spm_unit_size", year)
    return where(supplied, entered, where(spm_unit.nb_persons() == 1, 1, size))


class ma_ccfa_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.MA
    label = "Family size for Massachusetts Child Care Financial Assistance"
    documentation = (
        "606 CMR 10.02 includes parents or caregivers, their dependent children "
        "and dependent relatives. An entered spm_unit_size takes precedence "
        "even when several people are listed. Tax dependency and relationship to "
        "the filer approximate family support "
        "and kinship. A shared tax unit cannot distinguish an inferred spouse "
        "from an unrelated adult without explicit roles."
    )
    # PDF pages 4-5
    reference = "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4"

    def formula(spm_unit, period, parameters):
        parent = spm_unit.members("ma_ccfa_is_parent", period)
        return family_size(spm_unit, period, parent)
