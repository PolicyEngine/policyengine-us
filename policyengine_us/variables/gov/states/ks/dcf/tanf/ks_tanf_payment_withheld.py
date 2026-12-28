from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf import (
    ks_tanf_grant_before_minimum,
)


class ks_tanf_payment_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kansas TANF recipient whose payment is withheld"
    documentation = (
        "Whether the unit is eligible for Kansas TANF and takes it up, but gets "
        "no cash because its grant is below the minimum payment. The unit is "
        "still a TANF recipient for programs that ask about participation."
    )
    definition_period = MONTH
    defined_for = "ks_tanf_eligible"
    reference = (
        # K.A.R. 30-4-140(a)(2): "recipient status shall continue"
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=40",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm2510.htm#2510",
    )

    def formula(spm_unit, period, parameters):
        # Read the calculated grant, not ks_tanf, which is also $0 when it is
        # entered as $0 or abolished. An eligible unit whose grant rounds down
        # to $0 gets no payment either.
        grant = ks_tanf_grant_before_minimum(spm_unit, period, parameters)
        minimum_payment = parameters(period).gov.states.ks.dcf.tanf.minimum_payment
        takes_up = spm_unit("takes_up_tanf_if_eligible", period.this_year)
        abolished = parameters(period).gov.hhs.tanf.abolish_tanf
        return takes_up & ((grant < minimum_payment) | (grant == 0)) & (not abolished)
