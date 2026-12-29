from policyengine_us.model_api import *


def is_child(person, period, parameters):
    limit = parameters(period).gov.states.va.dss.tanf.eligibility.age_limit.non_student
    return (person("age_in_month", period) < limit) | person(
        "is_tax_unit_dependent", period.this_year
    )


def on_ssi(person, period):
    return person("receives_ssi", period) | (person("ssi", period) > 0)


class va_tanf_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Virginia TANF assistance unit"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Exclude SSI recipients along with their income. From November 2010, "
        "also exclude children who fail the immigration test, along with their "
        "income, and adults without eligible status. Their income is deemed from "
        "2015, when the model's grant standards begin. "
        "Child support on an adult record belongs to the child. The model still "
        "includes stepparents, grandparents and other adults living with a parent, "
        "and adult permanent residents in their first five years."
    )
    reference = (
        # Virginia TANF Manual, Chapter 300, PDF pages 8–9 and 71.
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=8",
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=71",
        # (B) and (C)
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section30/",
    )

    def formula(person, period, parameters):
        return ~on_ssi(person, period)

    def formula_2010_11(person, period, parameters):
        eligible = where(
            is_child(person, period, parameters),
            person("va_tanf_child_immigration_eligible", period),
            person("is_citizen_or_legal_immigrant", period.this_year),
        )
        return eligible & ~on_ssi(person, period)
