from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    is_dependent_child_in_case,
    is_ri_works_caregiver,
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

    def _base_member(person, period, parameters):
        p = parameters(period).gov.states.ri.dhs.works.income
        child = is_dependent_child_in_case(person, period, p.dependent_child_age_limit)
        caregiver = is_ri_works_caregiver(person, period, child)
        excluded = person("ri_works_is_excluded_from_assistance_unit", period) | (
            child & person("is_in_foster_care", period)
        )
        return (child | caregiver) & ~excluded

    def formula_2008_07_01(person, period, parameters):
        base = ri_works_assistance_unit_member._base_member(person, period, parameters)
        ssi_excluded = person("receives_ssi", period) | (person("ssi", period) > 0)
        return base & ~ssi_excluded

    def formula_2008_10_01(person, period, parameters):
        # Section 2.18.3(A) applies the assistance-unit rules in section 2.4,
        # which exclude people who do not meet the immigration requirements or
        # who receive SSI.
        base = ri_works_assistance_unit_member._base_member(person, period, parameters)
        immigration_eligible = person("ri_works_immigration_status_eligible", period)
        excluded_for_ssi = person("ri_works_excluded_for_ssi", period)
        return base & immigration_eligible & ~excluded_for_ssi
