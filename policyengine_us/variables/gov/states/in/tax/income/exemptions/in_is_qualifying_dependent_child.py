from policyengine_us.model_api import *


class in_is_qualifying_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Indiana additional exemption qualifying dependent child"
    definition_period = YEAR
    reference = (
        "http://iga.in.gov/legislative/laws/2021/ic/titles/006#6-3-1-3.5",  # (5)(B)(i)
        "https://www.in.gov/dor/files/ib117.pdf#page=2",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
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
        return dependent & age_qualifies & ~filer_is_dependent
