from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.ca_calworks_receives_aid import (
    receives_calworks_aid,
)


class ca_calworks_receives_aid_with_take_up(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Takes up CalWORKs and is considered to receive aid"
    documentation = (
        "A family whose grant is withheld because it is under $10 is "
        '"considered to have received a payment for all other purposes" (MPP '
        "44-315.5). Lists of qualifying programs and the SNAP student rule read "
        "this variable next to tanf, which counts paid grants only. A unit that counts "
        "another adult (ca_tanf_has_other_adult) qualifies through a paid grant only."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/12EAS.docx?ver=2024-10-31-081646-803",
        "https://www.ecfr.gov/current/title-45/section-233.20#p-233.20(a)(3)(viii)",
    )

    def formula(spm_unit, period, parameters):
        receives_aid = receives_calworks_aid(spm_unit, period, "tanf", parameters)
        # A paid grant qualifies the family through tanf. So only a withheld grant
        # depends on the unit's adults.
        withheld = receives_aid & (spm_unit("tanf", period) <= 0)
        if not np.any(withheld):
            return receives_aid
        return receives_aid & ~(withheld & spm_unit("ca_tanf_has_other_adult", period))
