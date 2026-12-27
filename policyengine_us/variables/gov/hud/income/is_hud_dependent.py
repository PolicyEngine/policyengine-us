from policyengine_us.model_api import *


class is_hud_dependent(Variable):
    value_type = bool
    entity = Person
    label = "HUD dependent"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-24/section-5.603",
        "https://uscode.house.gov/us/usc/t42/s1437a/#b-3-E",
    )

    def formula(person, period, parameters):
        is_household_head = person("is_household_head", period)
        has_household_head = person.spm_unit.any(is_household_head)
        # When no household head is designated (e.g., API requests that do
        # not supply is_household_head), treat the oldest member of the SPM
        # unit as the family head.
        age = person("age", period)
        is_oldest_member = person.get_rank(person.spm_unit, -age) == 0
        is_head = where(has_household_head, is_household_head, is_oldest_member)
        is_head_spouse = (
            person.tax_unit.any(is_head)
            & person("is_tax_unit_head_or_spouse", period)
            & ~is_head
        )
        is_hud_head_or_spouse = is_head | is_head_spouse
        # The "person with disabilities" definition (42 U.S.C. 1437a(b)(3)(E))
        # includes the section 223 SSA disability standard, so the SSI/SSDI
        # paths qualify alongside the generic disability flag. SSDI receipt
        # is a modeling proxy for the section 223 definition: the statute
        # turns on the impairment, not on receipt.
        meets_dependent_condition = (
            person("is_child", period)
            | person("is_disabled", period)
            | person("is_ssi_disabled", period)
            | (person("social_security_disability", period) > 0)
            | person("is_full_time_student", period)
        )
        is_foster = person("is_in_foster_care", period)
        return ~is_hud_head_or_spouse & meets_dependent_condition & ~is_foster
