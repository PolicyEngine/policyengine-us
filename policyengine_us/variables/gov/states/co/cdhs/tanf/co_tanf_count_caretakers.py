from policyengine_us.model_api import *


class co_tanf_count_caretakers(Variable):
    value_type = int
    entity = SPMUnit
    label = "Colorado TANF number of caretakers for the assistance standards"
    definition_period = YEAR

    def formula(spm_unit, period, parameters):
        adults = spm_unit("spm_unit_count_adults", period)
        older_students = add(spm_unit, period, ["co_tanf_is_older_dependent_student"])
        return max_(adults - older_students, 0)
