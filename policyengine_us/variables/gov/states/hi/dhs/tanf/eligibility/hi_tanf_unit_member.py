from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi


class hi_tanf_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Person whose needs and income count for Hawaii TANF"
    definition_period = MONTH
    # HAR 17-656.1-15(e): a unit that qualifies only through a pregnancy is the
    # pregnant person alone.
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18",
        # HAR 17-656.1-17(a) excludes SSI recipients and their income.
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(person, period, parameters):
        pregnancy_only = person.spm_unit("hi_tanf_pregnancy_only", period)
        included = ~pregnancy_only | person("hi_tanf_pregnant_applicant", period)
        return included & ~receives_ssi(person, period)
