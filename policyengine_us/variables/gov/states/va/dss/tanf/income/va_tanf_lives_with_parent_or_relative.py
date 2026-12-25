from policyengine_us.model_api import *


class va_tanf_lives_with_parent_or_relative(Variable):
    value_type = bool
    entity = Person
    label = "Lives with a parent or relative for Virginia TANF"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section10/"
    )
    documentation = (
        "Whether the child lives with a parent or relative. Supply the "
        "relationship when known. Another member of the SPM unit is used "
        "as a proxy for a parent or relative when this input is absent."
    )

    def formula(person, period, parameters):
        return person.spm_unit("spm_unit_size", period.this_year) > 1
