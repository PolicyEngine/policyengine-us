from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    ssi_state_supplement,
)
from policyengine_us.variables.gov.states.ca.cdss.capi._ca_capi_ssi_ssp_standard import (
    ca_capi_couple_computation,
)
from policyengine_us.variables.gov.states.ca.cdss.state_supplement._ca_state_supplement_rates import (
    ca_state_supplement_rates,
)


class ca_state_supplement_person(Variable):
    value_type = float
    entity = Person
    label = "California state supplement per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=12150",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=12200",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058",
        "https://www.law.cornell.edu/cfr/text/20/416.1160",
        "https://www.law.cornell.edu/cfr/text/20/416.1161",
        "https://www.law.cornell.edu/cfr/text/20/416.2025",
        "https://www.cdss.ca.gov/Portals/9/CAPI/CAPI_Regulations-Accessible.pdf#page=25",
    )

    def formula(person, period, parameters):
        # A couple with one spouse in a Title XIX facility is computed
        # separately, including when only the California input marks it (20 CFR
        # 416.414(b)(3)).
        joint = person(
            "ssi_couple_computation_applies", period
        ) & ca_capi_couple_computation(person, period)
        individual_rate, couple_rate = ca_state_supplement_rates(
            person, period, parameters, joint
        )
        # SSA administers the supplement, so the federal income, couple,
        # deeming and rounding rules apply (POMS SI 01415.058 A).
        return ssi_state_supplement(
            person, period, parameters, individual_rate, couple_rate, joint=joint
        )
