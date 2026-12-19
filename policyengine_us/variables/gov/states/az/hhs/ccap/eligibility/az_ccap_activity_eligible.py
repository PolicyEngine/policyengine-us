from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.ccap.eligibility.az_ccap_categorically_eligible import (
    foster_children_only,
)


class az_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Arizona Child Care Assistance Program based on activity"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://des.az.gov/services/child-and-family/child-care/how-apply-for-child-care-assistance",
        # PDF pages 26-28
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=26",
    )

    def formula(spm_unit, period, parameters):
        # R6-5-4912 qualifying activities: employment, education/training (with a
        # work requirement for adults), teen-parent education, inability to provide
        # care, drug/alcohol rehabilitation, court-ordered community service, and a
        # shelter case plan. We model employment and inability to provide care
        # (is_disabled); we don't separately track rehabilitation, court-ordered
        # community service, or shelter case plans at the moment.
        p = parameters(period).gov.states.az.hhs.ccap.eligibility
        person = spm_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # R6-5-4912(A)(1): employment, full or part-time, is a qualifying activity.
        # Use pre-labor-supply-response hours so a reform's behavioral change in
        # hours worked cannot feed back into this eligibility gate.
        working = person("weekly_hours_worked_before_lsr", period.this_year) > 0
        # R6-5-4912(A)(3) requires adults using education as their activity to also
        # work an average of >=20 hours/week (already captured by `working`), so
        # education on its own only qualifies teen parents (A)(4): a parent under
        # the teen-parent age limit attending secondary school (high school / GED /
        # ESOL / remedial).
        teen_parent_in_school = (
            (person("age", period.this_year) < p.teen_parent_age_limit)
            & person("is_in_secondary_school", period.this_year)
            & person("is_parent", period.this_year)
        )
        unable_to_care = person("is_disabled", period.this_year)
        eligible_person = working | teen_parent_in_school | unable_to_care
        all_parents_active = spm_unit.sum(head_or_spouse & ~eligible_person) == 0
        # R6-5-4912(B)(9)(a): a CPS case plan covers the family, while a
        # foster care case plan establishes need only for the foster child.
        protective_need = spm_unit.any(
            person("receives_or_needs_protective_services", period.this_year)
        )
        return (
            all_parents_active
            | protective_need
            | foster_children_only(spm_unit, period)
        )
