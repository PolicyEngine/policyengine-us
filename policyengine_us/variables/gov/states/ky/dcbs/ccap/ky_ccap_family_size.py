from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import family_total


class ky_ccap_family_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Family size for Kentucky CCAP"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=7"

    def formula(spm_unit, period, parameters):
        # Preserve a supplied size for members missing from a partial roster.
        # An entered zero elsewhere cannot erase this family's members.
        size = spm_unit("spm_unit_size", period.this_year)
        unlisted = max_(size - spm_unit.nb_persons(), 0)
        member = spm_unit.members("ky_ccap_is_family_member", period)
        return family_total(spm_unit, period, member) + unlisted
