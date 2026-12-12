from policyengine_us.model_api import *


class ga_medicaid_parent_is_incapacitated(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Parent has a qualifying physical or mental incapacity for Georgia Medicaid"
    documentation = (
        "The parent's medically supported impairment substantially reduces or "
        "eliminates the ability to support or care for the child and is "
        "expected to last at least 30 days. Under 45 CFR 233.90(c)(1)(iv), a "
        "finding of eligibility for OASDI or SSI benefits based on disability "
        "or blindness is acceptable proof of incapacity, so a parent reported "
        "as disabled or blind, found disabled for SSI, or receiving Social "
        "Security disability benefits counts as incapacitated by default. "
        "Report this input for other incapacity; a reported value replaces the "
        "default."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/cfr/text/45/233.90#c_1_iv",
    )

    def formula(person, period, parameters):
        # Modeling decision: a parent reported as disabled or blind, found disabled for
        # SSI, or receiving Social Security disability benefits counts as incapacitated.
        disabled_or_blind = any_(
            person, period, ["is_disabled", "is_blind", "is_ssi_disabled"]
        )
        receives_ssdi = person("social_security_disability", period) > 0
        return disabled_or_blind | receives_ssdi
