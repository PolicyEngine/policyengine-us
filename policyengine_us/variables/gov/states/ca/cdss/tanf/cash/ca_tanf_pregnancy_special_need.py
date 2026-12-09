from policyengine_us.model_api import *


class ca_tanf_pregnancy_special_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs pregnancy special need payment"
    unit = USD
    documentation = (
        "The pregnancy special need amount before the CalWORKs eligibility "
        "check. Only ca_tanf, which gates on eligibility, pays it."
    )
    definition_period = MONTH
    # The recipient financial test reads this payment, so CalWORKs
    # eligibility is applied in ca_tanf rather than here.
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11450.",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/11EAS.docx",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-140.pdf#page=4",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.special_needs
        person = spm_unit.members
        pregnant = person("is_pregnant", period.this_year)
        immigration_eligible = person(
            "ca_tanf_immigration_status_eligible_person", period.this_year
        )
        # Per MPP 82-832.1(d), SSI/SSP recipients are excluded from the AU,
        # so a pregnant SSI/SSP recipient does not get the payment.
        is_member = person("ca_tanf_is_assistance_unit_member", period.this_year)
        eligible_pregnant_people = spm_unit.sum(
            pregnant & immigration_eligible & is_member
        )
        return eligible_pregnant_people * p.pregnancy
