from policyengine_us.model_api import *


class part_d_lis_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in the Medicare Part D low-income subsidy"
    documentation = (
        "Medicare pays the subsidy only for people enrolled in a Part D plan "
        "(medicare_part_d_enrolled). Full-benefit dual enrollees, Supplemental "
        "Security Income recipients, and known Medicare Savings Program "
        "participants get the subsidy without applying. People in a plan who "
        "qualify by the means tests or the MSP eligibility proxy use the Extra "
        "Help take-up input. CMS enrolls "
        "subsidy-eligible people who don't choose a plan, and any of them "
        "can decline (42 CFR 423.34(d)(1) and (e)). Qualifying covered "
        "retirees, whose employer retiree drug coverage qualifies for the "
        "retiree drug subsidy, are the exception: CMS enrolls only the "
        "full-benefit dual eligibles among them whose plan sponsor it "
        "approved for that subsidy, and only if they confirm that they want "
        "a plan (423.34(d)(3)). So microdata that set "
        "takes_up_medicare_part_d_if_eligible should set it true for "
        "subsidy-eligible beneficiaries other than those who decline "
        "and covered retirees who don't choose a plan; a person whose Part D "
        "input is false gets no subsidy. A beneficiary with a prior second-half "
        "deeming determination keeps the subsidy for the following year."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 2-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=2",
        # PDF pages 2-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=2",
        # PDF pages 1-2
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec423-34.pdf#page=1",
    )
    defined_for = "part_d_lis_eligible"

    def formula_2006(person, period, parameters):
        in_part_d = person("medicare_part_d_enrolled", period)
        automatic = person("part_d_lis_automatic_enrollment", period)
        carryover = person("part_d_lis_deemed_in_second_half", period.last_year)
        takes_up = person("takes_up_part_d_lis_if_eligible", period)
        return in_part_d & (automatic | carryover | takes_up)
