from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.ccap.eligibility.az_ccap_eligible import (
    assisted_children,
)


class az_ccap_assisted_child(Variable):
    value_type = bool
    entity = Person
    label = "Child selected for Arizona Child Care Assistance"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/46/00803.htm",
        # R6-5-4918(D), PDF pages 36-37.
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=36",
    )

    def formula(person, period, parameters):
        limit = parameters(
            period
        ).gov.states.az.hhs.ccap.eligibility.max_assisted_children
        spm_unit = person.spm_unit
        eligible_child = assisted_children(
            spm_unit.reference_entity, period
        ) & spm_unit("az_ccap_eligible", period)
        exempt = spm_unit("az_ccap_categorically_eligible", period) | spm_unit(
            "az_ccap_transitional_child_care", period
        )
        # Foster referrals do not use a place on the parent's separate application.
        foster = person("is_in_foster_care", period)
        candidates = eligible_child & ~foster
        designated = candidates & person("az_ccap_designated_child", period)
        complete_designation = spm_unit.sum(designated) == limit
        age = person("age", period.this_year)
        # R6-5-4918(D)(2)-(3): use a full family designation or the youngest children.
        youngest = person.get_rank(spm_unit, age, condition=candidates) < limit
        selected = where(complete_designation, designated, youngest)
        return eligible_child & (foster | exempt | selected)
