from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    is_in_adults_family,
)


class ia_cca_family_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Iowa CCA family size"
    documentation = """
    This is the family on the adults' application. If parent ids show that a
    minor parent applies too, those are two families, and the minor's child in
    care counts only in the minor's. Someone whom the entries show to be outside
    the family doesn't count (ia_cca_outside_family). Where the entries don't
    show the family, everyone in the SPM unit counts here.
    """
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://hhs.iowa.gov/media/3816/download#page=60",
    ]

    def formula(spm_unit, period, parameters):
        in_family = is_in_adults_family(spm_unit.members, period, parameters)
        return where(
            spm_unit("ia_cca_uses_family_rules", period),
            max_(spm_unit.sum(in_family), 1),
            spm_unit("spm_unit_size", period.this_year),
        )
