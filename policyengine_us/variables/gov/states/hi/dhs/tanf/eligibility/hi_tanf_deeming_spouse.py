from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi
from policyengine_us.variables.gov.states.hi.dhs.tanf._home import count_at_home


class hi_tanf_deeming_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Spouse whose income is deemed to a Hawaii TANF pregnancy-only unit"
    definition_period = MONTH
    # HAR 17-656.1-17(a) and (e).
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=19",
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=20",
    )
    defined_for = StateCode.HI
    documentation = (
        "The marital unit stands for a legal marriage. Unmarried adults need "
        "separate marital units."
    )

    def formula(person, period, parameters):
        in_unit = person("hi_tanf_unit_member", period)
        same_unit = person.spm_unit("hi_tanf_pregnancy_only", period)
        resident_spouse = count_at_home(person, in_unit, person.marital_unit) > 0
        return ~in_unit & same_unit & resident_spouse & ~receives_ssi(person, period)
