from policyengine_us.model_api import *


class shares_childcare_bill(Variable):
    value_type = bool
    entity = Person
    label = "Takes a share of the SPM unit's child care bill"
    definition_period = YEAR
    documentation = (
        "Whether pre_subsidy_childcare_expenses gives this person an equal "
        "share of spm_unit_pre_subsidy_childcare_expenses. Children under 18 "
        "share the bill. In a unit with no one under 18, the bill belongs to "
        "the members whom federal rules let a state's child care subsidy "
        "cover up to their 19th birthday: those who cannot care for "
        "themselves or are under court supervision. This says whose care the "
        "bill pays for, not which program covers that person."
    )
    reference = "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(1)(ii)"

    def formula(person, period, parameters):
        age_limit = parameters(period).gov.hhs.ccdf.older_child_age_limit
        is_child = person("is_child", period)
        unit_has_child = person.spm_unit.any(is_child)
        # States test the federal condition with different inputs: Georgia and
        # most others read is_disabled, and New Mexico and West Virginia read
        # has_developmental_delay.
        needs_care = (
            person("is_disabled", period)
            | person("is_incapable_of_self_care", period)
            | person("has_developmental_delay", period)
            | person("is_under_court_supervision", period)
        )
        older_child = needs_care & (person("age", period) < age_limit)
        return where(unit_has_child, is_child, older_child)
