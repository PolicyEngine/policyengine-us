from policyengine_us.model_api import *


class ca_tanf_pregnancy_special_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs pregnancy special need payment"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_tanf_eligible"
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11450.",
        "https://www.cdss.ca.gov/Portals/9/Regs/Man/EAS/11EAS.docx",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-140.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.special_needs
        person = spm_unit.members
        pregnant = person("is_pregnant", period.this_year)
        immigration_eligible = person(
            "ca_tanf_immigration_status_eligible_person", period.this_year
        )
        eligible_pregnant_people = spm_unit.sum(pregnant & immigration_eligible)
        return eligible_pregnant_people * p.pregnancy
