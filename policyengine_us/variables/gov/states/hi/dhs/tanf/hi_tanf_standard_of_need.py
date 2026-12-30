from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import standard_of_need


class hi_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF Standard of Need"
    unit = USD
    definition_period = MONTH
    reference = (
        # HAR 17-678-4, PDF pages 7-8.
        "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7",
        "https://aspe.hhs.gov/2006-hhs-poverty-guidelines",
        # HAR 17-656.1-15(d) and 17-656.1-17(a).
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=19",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_need
        size = where(
            spm_unit("hi_tanf_pregnancy_only", period),
            1,
            spm_unit("spm_unit_size", period.this_year)
            - spm_unit.sum(receives_ssi(spm_unit.members, period)),
        )
        return standard_of_need(size, p)
