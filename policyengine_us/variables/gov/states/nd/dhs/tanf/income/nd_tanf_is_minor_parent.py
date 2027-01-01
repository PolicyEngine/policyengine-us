from policyengine_us.model_api import *


class nd_tanf_is_minor_parent(Variable):
    value_type = bool
    entity = Person
    label = "Minor parent whose student wages count for North Dakota TANF"
    documentation = """
    A person under 18 who never married and is a parent. The model reads a minor
    as a parent when a child count, a parent ID, is_mother or is_father says so,
    when they are the head or spouse of a tax unit with a dependent child, or
    when they are the oldest in a family with no adult. So a minor who heads a
    family with a younger brother or sister is read as a parent too. An entry for
    one person sets everybody without an entry to false, so enter it for each
    person in the run.
    """
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=33",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_15_30.htm",
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.nd.dhs.tanf.income.deductions
        # The student rule ends at 19, and a minor is a year younger.
        age_limit = p.student_earned_income_exclusion_age_limit - 1
        is_minor = person("age_in_month", period) < age_limit
        known_parent = (
            person("is_parent", year)
            | person("is_mother", year)
            | person("is_father", year)
        )
        child = person("is_tax_unit_dependent", year) & person(
            "is_person_demographic_tanf_eligible", period
        )
        heads_tax_unit = person(
            "is_tax_unit_head_or_spouse", year
        ) & person.tax_unit.any(child)
        # A family of minors has no tax unit head.
        oldest = person.get_rank(person.spm_unit, -person("age", year)) == 0
        heads_minors = (
            oldest
            & ~person.spm_unit.any(person("is_adult", year))
            & (person.spm_unit("spm_unit_size", year) > 1)
        )
        parent = known_parent | heads_tax_unit | heads_minors
        return is_minor & parent & ~person("nd_tanf_ever_married", period)
