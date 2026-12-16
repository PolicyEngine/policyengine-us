from policyengine_us.model_api import *


class co_tanf_count_children(Variable):
    value_type = int
    entity = SPMUnit
    label = "Colorado TANF number of children"
    definition_period = YEAR
    defined_for = StateCode.CO

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        child = person("is_child", period)
        older_student = person("co_tanf_is_older_dependent_student", period)
        unborn = person("is_pregnant", period)
        return spm_unit.sum(child | older_student) + spm_unit.sum(unborn)
