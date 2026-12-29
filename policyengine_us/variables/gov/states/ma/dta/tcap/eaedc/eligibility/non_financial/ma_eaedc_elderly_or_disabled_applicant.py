from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    meets_status_rule,
    tafdc_comes_first,
)


class ma_eaedc_elderly_or_disabled_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Elderly or disabled person who can apply for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "A head or spouse who is elderly or disabled, cannot get SSI, is not "
        "undocumented and is not reported as excluded from the assistance unit. "
        "While TAFDC would pay the home, three groups do not apply unless "
        "reported as included: the heads and spouses of the tax unit of a TAFDC "
        "dependent child, their spouses who file separately, and the people in "
        "the SPM unit whom that child names in parent_1_id or parent_2_id. "
        "Without parent IDs, an unmarried parent who files alone can still apply."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(1), (A)(2)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-600",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-440",
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXVII/Chapter117A/Section3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
        report = person("ma_eaedc_reported_assistance_unit_membership", period)
        candidate = (
            (report != report.possible_values.EXCLUDED)
            & ~person("is_incarcerated", period)
            & meets_status_rule(person, period)
            & ~tafdc_comes_first(person, period)
        )
        elderly = person("age_in_month", period) >= p.elderly
        disabled = person("is_disabled", period.this_year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        ssi_eligible = person("is_ssi_eligible", period)
        return candidate & head_or_spouse & ~ssi_eligible & (elderly | disabled)
