from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    age_in_month,
    is_dependent_child_in_case,
)


class ri_works_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Rhode Island Works assistance unit member"
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-8.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-10.htm",
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/5359.pdf#page=2",
        # PDF pages 31-32, 45, 129-130
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=31",
    )
    defined_for = StateCode.RI

    def formula_2008_07_01(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.ri.dhs.works.income
        child = is_dependent_child_in_case(person, period, p.dependent_child_age_limit)
        # Infer caregivers from the oldest person's tax unit. Filing a separate
        # return does not make an aged-out sibling a caregiver.
        age = age_in_month(person, period)
        oldest = age == person.spm_unit.max(age)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        caregiver = (
            person("is_parent", year)
            | person("ri_works_is_case_head", period)
            | person("is_pregnant", year)
            | (head_or_spouse & person.tax_unit.any(oldest))
        )
        excluded = (
            person("ri_works_is_excluded_from_assistance_unit", period)
            | person("receives_ssi", period)
            | (person("ssi", period) > 0)
            | (child & person("is_in_foster_care", period))
        )
        return (child | caregiver) & ~excluded

    def formula_2008_10_01(person, period, parameters):
        # Section 2.18.3(A) applies the assistance-unit rules in section 2.4,
        # which exclude people who do not meet the immigration requirements or
        # who receive SSI.
        member = ri_works_assistance_unit_member.formula_2008_07_01(
            person, period, parameters
        )
        immigration_eligible = person("ri_works_immigration_status_eligible", period)
        excluded_for_ssi = person("ri_works_excluded_for_ssi", period)
        return member & immigration_eligible & ~excluded_for_ssi
