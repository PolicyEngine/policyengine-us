from policyengine_us.model_api import *


class me_tanf_child_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF child-only assistance unit"
    definition_period = MONTH
    # Sections C.1 and E.2 of the federal SSI manual
    reference = "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500830404BOS"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # The child-only rates apply once an adult leaves the unit and no
        # adult remains. When a child leaves, the adult rates still apply.
        person = spm_unit.members
        adult = ~person("me_tanf_is_dependent_child", period)
        member = person("me_tanf_is_assistance_unit_member", period)
        return spm_unit.any(adult & ~member) & ~spm_unit.any(adult & member)
