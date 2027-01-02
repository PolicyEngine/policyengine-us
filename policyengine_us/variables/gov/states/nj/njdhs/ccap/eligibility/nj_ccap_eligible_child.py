from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.ccap.eligibility.nj_ccap_activity_eligible import (
    meets_activity_requirements,
    use_earlier_estimate,
)


class nj_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for New Jersey CCAP"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-15-5-2",
        # PDF pages 20, 35-37
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=20",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-21.pdf#page=2",
        "https://acf.gov/sites/default/files/documents/occ/NJ-Accepted-ACF118-CCDF-FFY-2025-2027-Appendix.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.ccap
        age = person("age", period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        # The FFY 2025-2027 Initial Plan (certified 2024-09-27; approved
        # 2024-11-09), section 2.2.1(c), and earlier plans elect the
        # 45 CFR 98.20(a)(1)(ii) court-supervision age extension through 18.
        # N.J.A.C. 10:15-1.3(a) lists the under-13 and under-19 disabled
        # children and the SSI, Title IV-E and N.J.A.C. 10:90-2.7
        # dependent-child cases, but no court route. Ordinary income, activity
        # and copay rules still apply.
        court_supervision = (
            person("is_under_court_supervision", period.this_year)
            & p.eligibility.court_supervision_extension
        )
        continuing_authorization = (
            person("nj_ccap_child_in_active_authorization", period)
            & p.eligibility.active_authorization_preserves_age_eligibility
        )
        base_age_eligible = where(
            is_disabled | court_supervision,
            age < p.age_threshold.special_needs,
            age < p.age_threshold.child,
        )
        age_eligible = base_age_eligible | continuing_authorization
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )
        standard_eligible = age_eligible & is_dependent & immigration_eligible
        # CP&P (Child Protective & Permanency) children are eligible
        # regardless of dependency or immigration status.
        protective = person("receives_or_needs_protective_services", period)
        foster = person("is_in_foster_care", period)
        categorical_eligible = age_eligible & (protective | foster)
        eligible = standard_eligible | categorical_eligible
        if period.start.year < 2024 and use_earlier_estimate(period):
            return eligible
        # A sibling cannot use another child's protection from reduced hours.
        active = person("nj_ccap_child_in_active_authorization", period)
        if active.any():
            unit = person.spm_unit.reference_entity
            protected_only = unit.any(active) & ~meets_activity_requirements(
                unit, period, parameters
            )
            eligible = eligible & (active | ~unit.project(protected_only))
        return eligible
