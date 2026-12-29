from policyengine_us.model_api import *


class ky_ktap_benefit_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Included in the Kentucky K-TAP benefit group"
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=3",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=3",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13743/document.engrossed.pdf#page=5",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=11",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        # Parent links take precedence. In their absence, use adult SPM
        # members as prospective caregivers, keeping school children in
        # their child role when their monthly age changes.
        year = period.this_year
        adult = person("is_adult", year)
        secondary = person("is_in_secondary_school", year)
        linked_child = (person("co_resident_parent_1_index", year) >= 0) | (
            person("co_resident_parent_2_index", year) >= 0
        )
        caregiver = person("is_parent", year) | (adult & ~secondary & ~linked_child)
        child = person("ky_ktap_is_child", period)
        # A person in school counts when the group has no other caregiver, or
        # when their husband or wife is one. A couple is a marital unit of
        # two. When no marital units are entered, the model pairs adults by
        # age, and it can pair a grandparent with a student of 19.
        no_caregiver = ~person.spm_unit.any(caregiver)
        couple = person.marital_unit.nb_persons() == 2
        spouse_is_caregiver = couple & person.marital_unit.any(caregiver)
        caregiver = caregiver | (
            (no_caregiver | spouse_is_caregiver) & ~child & ~linked_child
        )
        excluded = (
            person("receives_ssi", period)
            | (person("ssi", period) > 0)
            | person("ky_ktap_receives_state_supplementation", period)
            | person("ky_ktap_stepparent_without_common_child", period)
        )
        return (child | caregiver) & ~excluded
