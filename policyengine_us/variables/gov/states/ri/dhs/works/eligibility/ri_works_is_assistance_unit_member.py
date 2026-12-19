from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    age_in_month,
    is_dependent_child_in_case,
)


class ri_works_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Rhode Island Works assistance unit member"
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-8.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-10.htm",
        # PDF pages 31-32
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
        # R.I. Gen. Laws § 40-5.2-10(a)(2) applies from October 1, 2008.
        member = ri_works_is_assistance_unit_member.formula_2008_07_01(
            person, period, parameters
        )
        return member & person("is_citizen_or_legal_immigrant", period.this_year)
