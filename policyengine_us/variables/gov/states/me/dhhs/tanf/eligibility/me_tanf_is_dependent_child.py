from policyengine_us.model_api import *


class me_tanf_is_child_in_assistance_unit(Variable):
    value_type = bool
    entity = Person
    label = "Child in the Maine TANF assistance unit"
    documentation = (
        "Use the SPM unit as the assistance unit. The oldest member is treated "
        "as a caretaker if they are a parent. So are the head and spouse of a "
        "tax unit with a dependent, if the oldest member is one of them. "
        "me_tanf_is_dependent_child holds Maine's own age and school test."
    )
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=55",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=85",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=86",
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        oldest = age == person.spm_unit.max(age)
        # Chapter II, E(3)(b): a minor parent who is married, or who doesn't live
        # with an adult relative, maintains the home.
        filer = person("is_tax_unit_head_or_spouse", year)
        files_for_child = (
            filer & person.tax_unit.any(filer & oldest) & person.tax_unit.any(~filer)
        )
        caretaker = (oldest & person("is_parent", year)) | files_for_child
        # A monthly report of part-time school outweighs the year's answer.
        full_time_secondary = (
            person("me_tanf_is_full_time_student", year)
            & person("is_in_secondary_school", year)
            & ~person("me_tanf_part_time_secondary_student", period)
        )
        limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age_limit = where(full_time_secondary, limits.student, limits.non_student)
        return (age < age_limit) & ~caretaker
