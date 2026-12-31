from policyengine_us.model_api import *


class de_poc_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for Delaware Purchase of Care"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        "https://regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/11003.shtml",
        # PDF pages 17, 79
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/PurchaseofCareProviderHandbook_FINAL1_25_2023.pdf#page=17",
        "https://dhss.delaware.gov/dss/division-of-social-services/child-care-assistance/",
        "https://mychildde.org/wp-content/uploads/4.15.26-ACF-118-CCDF-FFY-2025-2027-For-Delaware.pdf#page=21",
    )

    def formula(person, period, parameters):
        return _eligible_child(person, period, parameters, False)

    def formula_2026_10_01(person, period, parameters):
        approved = person("de_poc_special_needs_approved", period)
        return _eligible_child(person, period, parameters, approved)


def _eligible_child(person, period, parameters, approved):
    p = parameters(period).gov.states.de.dss.poc
    age = person("age_in_month", period)
    is_disabled = person("is_disabled", period.this_year)
    # The FFY 2019-2021 through FFY 2025-2027 plans elect the
    # 45 CFR 98.20(a)(1)(ii) court-supervision age extension through 18.
    # Ordinary income, activity and copay rules still apply.
    court_supervision = (
        person("is_under_court_supervision", period.this_year)
        & p.eligibility.court_supervision_extension
    )
    age_eligible = where(
        is_disabled | approved | court_supervision,
        age < p.age_threshold.disabled_child,
        age < p.age_threshold.child,
    )
    is_dependent = person("is_tax_unit_dependent", period.this_year)
    immigration_eligible = person(
        "is_ccdf_immigration_eligible_child", period.this_year
    )
    standard_eligible = age_eligible & is_dependent & immigration_eligible
    # DSSM 11003.7.8(1)(D) also waives dependency and immigration for referrals.
    foster = person("is_in_foster_care", period)
    protective = person("receives_or_needs_protective_services", period)
    homeless = person.household("is_homeless", period.this_year)
    dfs_referral = person("de_poc_has_active_dfs_referral", period)
    categorical_eligible = age_eligible & (
        foster | protective | homeless | dfs_referral
    )
    return standard_eligible | categorical_eligible
