from policyengine_us.model_api import *


class in_is_qualifying_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Indiana additional exemption qualifying dependent child"
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-1-3.5",  # (a)(5)(A)-(B)
        "https://www.in.gov/dor/files/ib117.pdf#page=3",
        "https://forms.in.gov/Download.aspx?id=17336#page=26",
    )
    defined_for = StateCode.IN

    def formula(person, period, parameters):
        dependent = person("is_tax_unit_dependent", period) & ~person(
            "in_is_listed_separate_spouse", period
        )
        age = np.floor(person("age", period))
        student = person("is_full_time_student", period)
        max_ages = (
            parameters(period)
            .gov.states["in"]
            .tax.income.exemptions.qualifying_child.max_ages
        )
        max_age = where(student, max_ages.student, max_ages.non_student)
        age_qualifies = age <= max_age
        # A return on which the filer (or, if joint, either spouse) can be
        # claimed as a dependent has no dependents (IRC 152(b)(1)).
        filer_is_dependent = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # Only a son, daughter, stepchild, full-year foster child or ward of
        # a filer qualifies; other dependents, such as a grandchild, sibling,
        # niece or nephew, do not.
        child_or_ward = person("in_is_child_or_ward_of_filer", period)
        return dependent & age_qualifies & child_or_ward & ~filer_is_dependent
