from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    least_grant,
    outside_case,
)


class mt_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Montana Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    documentation = (
        "Montana counts activities such as job search and training toward "
        "a work plan. We assume compliance for applicants and recipients "
        "because paid hours alone cannot establish noncompliance. "
        "The paid-hours test stays where the entries don't show who is in the "
        "case and the grant could be more than twice the lowest lawful one. "
        "This concerns a home with another adult besides the child's parents, a "
        "couple who could be the child's relatives, a claimed grown child who "
        "isn't paid and could be the child's parent, care costs of a child "
        "outside the case, and a pregnant woman without an eligible child. "
        "Enter parent_1_id and parent_2_id, own_children_in_household or "
        "current_pregnancy_month to settle it. With enough paid hours, everybody "
        "in a home that stays open counts, and so does everybody in a home with "
        "two families. Use is_in_foster_care also for a child in a family "
        "home for whom foster care is paid, and enter care costs for the "
        "child or adult who receives the care."
    )
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF706.1.pdf#page=4",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF710.1.pdf",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.206",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.228",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.406",
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        # demographic_eligible checks for any eligible child/pregnant person;
        # has_assistance_unit_members checks AU size > 0, since a child can be
        # demographic-eligible but excluded from the AU by SSI or foster care.
        demographic_eligible = (
            add(spm_unit, period, ["mt_tanf_demographic_eligible_person"]) > 0
        )
        has_assistance_unit_members = (
            spm_unit("mt_tanf_assistance_unit_size", period) > 0
        )
        income_eligible = spm_unit("mt_tanf_income_eligible", period)
        resources_eligible = spm_unit("mt_tanf_resources_eligible", period)

        # Where the entries leave the case open, the grant can be up to twice the
        # lowest lawful one. Above that, the paid-hours test stays.
        grant = spm_unit("mt_tanf_payment_standard", period) - spm_unit(
            "mt_tanf_countable_income", period
        )
        outside, deemed = outside_case(spm_unit.members, period, parameters)
        least = least_grant(spm_unit, period, parameters, outside, deemed)
        case_is_clear = grant <= 2 * least
        # Enough paid hours give an open case the grant for everybody in the home,
        # and not one from which the parent ids leave somebody out.
        meets_paid_hours = spm_unit(
            "mt_tanf_meets_work_requirements", period
        ) & ~spm_unit.any(outside)

        return (
            demographic_eligible
            & has_assistance_unit_members
            & income_eligible
            & resources_eligible
            & (case_is_clear | meets_paid_hours)
        )
