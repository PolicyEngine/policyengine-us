from policyengine_us.model_api import *


class oh_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for Ohio CCAP"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-01_20221211.pdf",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-02_20251102.pdf#page=5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.oh.dcy.ccap.eligibility
        age = person("age", period.this_year)
        special_needs = person("oh_ccap_special_needs", period)
        application_age_limit = where(
            special_needs, p.special_needs_child_age_limit, p.child_age_limit
        )
        # OAC 5180:6-1-02(B)(3) protects only the child's current period.
        continuing = person.spm_unit("oh_ccap_enrolled", period) & person(
            "oh_ccap_child_age_continuation", period
        )
        age_limit = (
            application_age_limit + continuing * p.continuing_child_age_extension
        )
        age_eligible = age < age_limit
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )
        return age_eligible & immigration_eligible
