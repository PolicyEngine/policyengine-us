from policyengine_us.model_api import *


def foster_children_only(spm_unit, period):
    # R6-5-4904(C)(3) and R6-5-4914(D)(13): the foster referral covers
    # the whole application only when no other child is seeking care.
    person = spm_unit.members
    foster = person("is_in_foster_care", period)
    other_child = person("az_ccap_eligible_child", period) & ~foster
    return spm_unit.any(foster) & ~spm_unit.any(other_child)


class az_ccap_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Categorically eligible for Arizona Child Care Assistance without regard to income"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        # R6-5-4914(A) and (D)(13), pages 29-30
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=29",
        # R6-5-4904(C)(2)-(3)
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=22",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # Pre-labor-supply-response hours so a reform's behavioral change in hours
        # worked cannot feed back into this eligibility gate.
        employed = person("weekly_hours_worked_before_lsr", period.this_year) > 0
        # R6-5-4914(A)(1)-(A)(2): Cash Assistance / Jobs participants qualify without
        # regard to income only when they need child care to maintain employment, so
        # we require an employed head/spouse. (Jobs-program participation is folded
        # into Cash Assistance / TANF enrollment, as it is not separately tracked.)
        cash_assistance_for_work = spm_unit("is_tanf_enrolled", period) & spm_unit.any(
            head_or_spouse & employed
        )
        # R6-5-4914(A)(3): a protective services referral covers the family.
        protective_services = spm_unit.any(
            person("receives_or_needs_protective_services", period.this_year)
        )
        return (
            cash_assistance_for_work
            | protective_services
            | foster_children_only(spm_unit, period)
        )
