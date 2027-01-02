from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
)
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
        "An elderly person or a disabled head or spouse who cannot get SSI, is not "
        "undocumented and is not reported as excluded from the assistance unit. "
        "Before the January 2022 standards only heads and spouses apply. "
        "TAFDC takes priority for confirmed parents even when they report "
        "applying for EAEDC. A claimed elder on the child's return may be "
        "the other parent when links and own-child counts are incomplete."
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
        age = person("age_in_month", period)
        elderly = (age >= p.elderly) & ssi_age_reached(person, period, parameters)
        disabled = person("is_disabled", period.this_year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        if period.start < (2022, 1, 1):
            elderly &= head_or_spouse
        ssi_eligible = person("is_ssi_eligible", period)
        return candidate & ~ssi_eligible & (elderly | (disabled & head_or_spouse))
