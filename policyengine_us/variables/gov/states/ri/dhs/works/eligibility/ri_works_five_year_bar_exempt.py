from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class ri_works_five_year_bar_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from the Rhode Island Works five-year waiting period"
    definition_period = MONTH
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/PublicLaws/law08/law08100-16.htm",
        # PDF pages 11-12, 45-46
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=11",
        "https://rules.sos.ri.gov/Regulations/part/218-20-00-2",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title8/pdf/USCODE-2024-title8-chap14-subchapI-sec1613.pdf",
        "https://www.govinfo.gov/content/pkg/PLAW-117publ43/pdf/PLAW-117publ43.pdf#page=35",
        "https://www.govinfo.gov/content/pkg/PLAW-117publ128/pdf/PLAW-117publ128.pdf#page=8",
    )
    documentation = (
        "For section 2.5.6(C)(2) and (5), set this directly for entry before "
        "August 22, 1996 when the duration records a later status grant, "
        "Amerasian entrants, and qualifying unremarried surviving spouses "
        "outside the disabled-veteran survivor input. "
        "From September 30, 2021 the federal TANF list treats everyone "
        "paroled for at least one year as exempt. That is an approximation. "
        "8 U.S.C. 1613(b) does not exempt parolees as a group. Public Law "
        "117-43 section 2502 and Public Law 117-128 section 401 give certain "
        "Afghan and Ukrainian parolees the benefits available to refugees, "
        "and (5)(j) can cover them. Other parolees wait under (6)(b) unless "
        "another exemption applies, so the default over-grants to them. Set "
        "this false for them. Battered and T statuses approximate "
        "the petition and trafficking criteria. Veteran and military flags "
        "approximate honorable discharge and active duty. Marital units and "
        "tax dependents approximate family ties. Full-time secondary school "
        "attendance stands in for expected completion and foster care for "
        "receipt of foster care maintenance payments."
    )

    def formula_2008_10_01(person, period, parameters):
        p = parameters(period).gov.hhs.tanf
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        # Section 2.5.6(C)(5)(a)-(b), (d), (g)-(k).
        exempt_status = (
            np.isin(status.decode_to_str(), p.bar_exempt_immigration_statuses)
            | (status == statuses.QUALIFIED_BATTERED_NONCITIZEN)
            | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
            | (status == statuses.COFA_RESIDENT)
        )

        # 8 U.S.C. 1613(b)(2) incorporates 8 U.S.C. 1612(b)(2)(C)(iii),
        # exempting honorably discharged veterans, active-duty service members,
        # and their spouses and unmarried dependent children. Federal statute
        # controls where 218-RICR-20-00-2 section 2.5.6(C)(5)(e) omits a living
        # veteran's spouse and dependents.
        veteran = person("is_veteran", year)
        survivor = person("is_surviving_spouse_of_disabled_veteran", year) & (
            person.marital_unit.nb_persons() == 1
        )
        active = person("is_military", year)
        service_member = active | veteran
        self_or_spouse_service = person.marital_unit.any(service_member)
        parent_service = person.tax_unit.any(
            service_member & person("is_tax_unit_head_or_spouse", year)
        )
        # Sections 2.2(A)(9) and 40-5.2-8(a)(7) as enacted in 2008 use the
        # same limits. The federal TANF age parameters start later than RI Works.
        limits = _dependent_child_age_limits(period, parameters)
        student = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        child = person("age_in_month", period) < where(
            student, limits.student, limits.non_student
        )
        unmarried_dependent = (
            child
            & person("is_tax_unit_dependent", year)
            & ~person("dependent_lives_with_spouse", year)
            & ~person("is_in_foster_care", period)
        )
        return (
            exempt_status
            | survivor
            | self_or_spouse_service
            | (parent_service & unmarried_dependent)
        )


def _dependent_child_age_limits(period, parameters):
    if period.start.year < FIRST_MODELED_YEAR:
        period = f"{FIRST_MODELED_YEAR}-01-01"
    return parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
