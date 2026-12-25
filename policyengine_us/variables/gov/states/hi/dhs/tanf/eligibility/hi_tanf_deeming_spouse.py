from policyengine_us.model_api import *


class hi_tanf_deeming_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Spouse whose income is deemed to a Hawaii TANF pregnancy-only unit"
    definition_period = MONTH
    reference = "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=20"  # HAR 17-656.1-15
    defined_for = StateCode.HI
    documentation = (
        "The marital unit stands for a legal marriage. Unmarried adults need "
        "separate marital units."
    )

    def formula(person, period, parameters):
        in_unit = person("hi_tanf_unit_member", period)
        same_unit = person.spm_unit("hi_tanf_pregnancy_only", period)
        return ~in_unit & same_unit & person.marital_unit.any(in_unit)
