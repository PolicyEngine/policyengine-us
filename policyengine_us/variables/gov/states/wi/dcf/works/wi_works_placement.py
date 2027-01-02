from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works.wi_works_unsubsidized_hours import (
    payment_hours,
)
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    arp_applicants,
    cmc_applicants,
    custodial_applicants,
    qualified_applicants,
)


class WIWorksPlacement(Enum):
    CSJ = "Community Service Job"
    W2_TRANSITION = "W-2 Transition"
    CMC = "Custodial Parent of Infant"
    ARP = "At Risk Pregnancy"
    NONE = "None"


class wi_works_placement(Variable):
    value_type = Enum
    entity = SPMUnit
    label = "Wisconsin Works placement type"
    definition_period = MONTH
    possible_values = WIWorksPlacement
    default_value = WIWorksPlacement.CSJ
    defined_for = StateCode.WI
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/148",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/07/7.4.1_Community_Service_Jobs_(CSJ).htm",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/07/7.4.3_Custodial_Parent_of_an_Infant_CMC_.htm",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/07/7.4.4_At_Risk_Pregnancy.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wi.dcf.works.placement
        person = spm_unit.members

        custodial = custodial_applicants(person, period, parameters)
        qualified = qualified_applicants(person, period)
        can_receive_cmc = spm_unit.any(
            cmc_applicants(person, period, parameters, p, custodial, qualified)
        )
        can_receive_arp = spm_unit.any(
            arp_applicants(person, period, p, custodial, qualified)
        )

        # W-2 Manual 7.4.1.5: 30 or more unsubsidized hours rules out a CSJ, from
        # 1999 Wisconsin Act 9. The manual reserves prorated CSJs for participants
        # who can't add hours or jobs. We don't model that limit, so the share
        # applies to any CSJ placement under 30 hours.
        hours = payment_hours(spm_unit, period, parameters)
        pregnancy_without_custody = spm_unit.any(
            person("is_pregnant", period)
        ) & ~spm_unit.any(custodial & qualified)
        no_csj = (p.csj_share.calc(hours) == 0) | pregnancy_without_custody

        # Priority: CMC > ARP > no CSJ > CSJ (W2_T requires agency assessment)
        return select(
            [can_receive_cmc, can_receive_arp, no_csj],
            [WIWorksPlacement.CMC, WIWorksPlacement.ARP, WIWorksPlacement.NONE],
            default=WIWorksPlacement.CSJ,
        )
