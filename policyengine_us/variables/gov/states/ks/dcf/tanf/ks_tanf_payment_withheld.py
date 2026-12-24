from policyengine_us.model_api import *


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
        # An eligible unit always has a positive budgetary deficit, so it gets
        # $0 only when the minimum payment or the whole-dollar rule withholds it.
        takes_up = spm_unit("takes_up_tanf_if_eligible", period.this_year)
        abolished = parameters(period).gov.hhs.tanf.abolish_tanf
        return takes_up & (spm_unit("ks_tanf", period) == 0) & (not abolished)
