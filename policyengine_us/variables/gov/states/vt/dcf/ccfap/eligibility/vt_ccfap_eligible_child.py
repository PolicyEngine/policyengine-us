from policyengine_us.model_api import *


class vt_ccfap_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Eligible child for Vermont CCFAP"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=4",
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        "https://dcf.vermont.gov/cdd-blog/act-76-and-ccfap-updates-june-2024",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dcf.ccfap
        age = person("age", period.this_year)
        has_special_needs = person("is_disabled", period.this_year)
        court_supervision = person("is_under_court_supervision", period.this_year)
        age_limit = where(
            has_special_needs | court_supervision,
            p.age_threshold.special_needs,
            p.age_threshold.base,
        )
        age_eligible = age < age_limit
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        # Under the Act 76 rollout, the requirement that participating
        # children have an eligible citizenship status ended June 30, 2024;
        # DCF covers federally ineligible children with state funds.
        immigration_eligible = where(
            p.immigration_test_in_effect,
            person("is_ccdf_immigration_eligible_child", period.this_year),
            True,
        )
        return age_eligible & is_dependent & immigration_eligible

    def formula_2024_10_07(person, period, parameters):
        eligible_child = vt_ccfap_eligible_child.formula(person, period, parameters)
        year = period.this_year
        asset_eligible = person.spm_unit("is_ccdf_asset_eligible", year)
        # The authorization waives the asset limit for this child.
        protective = person("receives_or_needs_protective_services", year)
        return eligible_child & (asset_eligible | protective)
