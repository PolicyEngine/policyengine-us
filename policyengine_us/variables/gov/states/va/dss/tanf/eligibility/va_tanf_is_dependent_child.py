from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class va_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia TANF dependent-child age and living arrangement rules"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Use linked parents across SPM units in the same household. Otherwise "
        "related adults in the same SPM unit approximate caretaker relatives. "
        "In an SPM unit with no tax unit head or spouse, all members count as "
        "related to each other regardless of what is_related_to_head_or_spouse "
        "says about their relationship to the person claiming them. "
        "Supply va_tanf_authorized_placement for other known arrangements. "
        "From age 18, enter is_full_time_student as well: the model assumes "
        "full-time attendance only up to age 17. "
        "Supply dependent-child overrides for every person "
        "in the simulation for the month."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-602/",
        "https://legacylis.virginia.gov/cgi-bin/legp604.exe?191+ful+CHAP0376",
        "https://law.lis.virginia.gov/constitution/article4/section13/",
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-607/",
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        p = parameters(period).gov.states.va.dss.tanf.eligibility.age_limit
        # 2019 Acts ch. 376, regular-session effective date under
        # Virginia Constitution art. IV, section 13.
        if period.start < (2019, 7, 1):
            school_test = person("va_tanf_expected_to_finish_before_19", period)
        else:
            school_test = person("is_full_time_student", year)
        student = person("is_in_secondary_school", year) & school_test
        age_eligible = (age >= 0) & (age < where(student, p.student, p.non_student))

        first, second = co_resident_parent_indices(person, year)
        related = person("is_related_to_head_or_spouse", year) | ~person.spm_unit.any(
            person("is_tax_unit_head_or_spouse", year)
        )
        adult = age >= p.non_student
        relative = related & adult
        with_relative = related & (person.spm_unit.sum(relative) > relative)
        placement = person("va_tanf_authorized_placement", period)

        # Section 63.2-607: an unmarried minor parent and infant alone
        # cannot supply each other's required supervision.
        parent = (
            person("is_parent", year)
            | person("is_mother", year)
            | person("is_father", year)
        )
        independent = person("va_tanf_minor_parent_exempt", period) | person(
            "is_ssi_married", year
        )
        supervised = (
            with_relative
            | placement
            | ((first >= 0) & adult[first])
            | ((second >= 0) & adult[second])
        )
        caretaker = adult | (parent & (independent | supervised))
        with_parent = ((first >= 0) & caretaker[first]) | (
            (second >= 0) & caretaker[second]
        )
        relative = related & caretaker
        with_relative = related & (person.spm_unit.sum(relative) > relative)
        return age_eligible & (with_parent | with_relative | placement)
