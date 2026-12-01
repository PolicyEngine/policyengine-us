from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    applicant_status,
    arp_applicants,
    custodial_applicants,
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

        # CMC: Custodial Parent of Infant (child 8 weeks old or less;
        # 12 weeks before 2012). The limit is in weeks and age is in years.
        # An age of 0 in whole-year inputs meets the age limit.
        age_in_weeks = person("age", period.this_year) * WEEKS_IN_YEAR
        has_infant = spm_unit.any(age_in_weeks <= p.cmc_infant_age_limit)
        custodial = custodial_applicants(person, period, parameters)
        # Custodial parents and their spouses identify adults in the W-2 group.
        group_adult = person("is_adult", period.this_year) & (
            custodial | person.marital_unit.any(custodial)
        )
        works = person("weekly_hours_worked_before_lsr", period.this_year) > 0
        other_adult_works = (spm_unit.sum(group_adult) > 1) & spm_unit.any(
            group_adult & works
        )
        can_receive_cmc = has_infant & ~(
            p.cmc_excludes_working_group_adult & other_adult_works
        )

        _, _, qualified = applicant_status(person, period)
        late_pregnancy, qualified_arp = arp_applicants(person, period, p, qualified)
        requires_qualified_arp = p.arp_requires_qualified_unmarried_applicant
        can_receive_arp = spm_unit.any(
            where(requires_qualified_arp, qualified_arp, late_pregnancy)
        )

        # W-2 Manual 7.4.1.5: 30 or more unsubsidized hours rules out a CSJ, from
        # 1999 Wisconsin Act 9. The manual reserves prorated CSJs for participants
        # who can't add hours or jobs. We don't model that limit, so the share
        # applies to any CSJ placement under 30 hours.
        hours = spm_unit("wi_works_unsubsidized_hours", period)
        pregnancy_without_custody = (
            requires_qualified_arp
            & spm_unit.any(late_pregnancy)
            & ~spm_unit.any(custodial)
        )
        no_csj = (p.csj_share.calc(hours) == 0) | pregnancy_without_custody

        # Priority: CMC > ARP > no CSJ > CSJ (W2_T requires agency assessment)
        return select(
            [can_receive_cmc, can_receive_arp, no_csj],
            [WIWorksPlacement.CMC, WIWorksPlacement.ARP, WIWorksPlacement.NONE],
            default=WIWorksPlacement.CSJ,
        )
