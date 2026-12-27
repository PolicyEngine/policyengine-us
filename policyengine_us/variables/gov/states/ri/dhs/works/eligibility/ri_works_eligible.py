from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ri.dhs.works.income._dependent_child import (
    is_dependent_child_in_case,
)


class ri_works_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Rhode Island Works"
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-8.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-10.htm",
        # PDF pages 32, 45-46
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=32",
        "https://rules.sos.ri.gov/Regulations/part/218-20-00-2",
        "https://dhs.ri.gov/programs-and-services/ri-works-program/eligibility-how-apply",
    )
    defined_for = StateCode.RI

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("ri_works_income_eligible", period)
        resource_eligible = spm_unit("ri_works_resource_eligible", period)
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period) > 0
        return income_eligible & resource_eligible & demographic_eligible

    def formula_2008_10_01(spm_unit, period, parameters):
        income_eligible = spm_unit("ri_works_income_eligible", period)
        resource_eligible = spm_unit("ri_works_resource_eligible", period)
        person = spm_unit.members
        p = parameters(period).gov.states.ri.dhs.works.income
        child = is_dependent_child_in_case(person, period, p.dependent_child_age_limit)
        ri_person_demographic = (child & ~person("is_in_foster_care", period)) | person(
            "is_pregnant", period.this_year
        )
        generic_person_demographic = person(
            "is_person_demographic_tanf_eligible", period
        )
        immigration_eligible = person("ri_works_immigration_status_eligible", period)
        # Under R.I. Gen. Laws 40-5.2-8(a)(9), 40-5.2-10(a), and 218-RICR-20-00-2
        # sections 2.4.1-2.4.3 and 2.5.6(C), the qualifying child or pregnant
        # person must meet RI dependent-child and immigration rules (an eligible
        # SSI child can still qualify a needy caretaker relative). Preserve
        # unit-level is_demographic_tanf_eligible overrides when no child/pregnant
        # person is modeled, while honoring RI's turning-18 month rule.
        generic_demo = spm_unit("is_demographic_tanf_eligible", period) > 0
        ri_extra = spm_unit.any(ri_person_demographic & ~generic_person_demographic)
        qualifying_member_eligible = where(
            ri_extra,
            spm_unit.any(ri_person_demographic & immigration_eligible),
            generic_demo
            & where(
                spm_unit.any(generic_person_demographic),
                spm_unit.any(ri_person_demographic & immigration_eligible),
                True,
            ),
        )
        member = person("ri_works_assistance_unit_member", period)
        return (
            income_eligible
            & resource_eligible
            & qualifying_member_eligible
            & spm_unit.any(member)
        )
