from policyengine_us.model_api import *


class is_medicaid_work_requirement_in_effect(Variable):
    value_type = bool
    entity = Person
    label = "Federal Medicaid work requirement in effect for the person"
    definition_period = YEAR
    documentation = (
        "In 2026 early enforcement requires a reported review. In 2027, "
        "states delaying enforcement require an application or renewal at "
        "or after the corresponding start month. Without a review the "
        "annual result reflects the protected part of the year. States "
        "without a delay enforce the requirement all year. "
        "The annual Medicaid work requirement test uses "
        "representative monthly activity and income. Supply the result of "
        "an individual review of the applicable lookback period as "
        "medicaid_work_requirement_eligible when available."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/smd26006.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        state = person.household("state_code", period)
        start = (
            p.delayed_enforcement_start_month
            if p.applies
            else p.early_enforcement_start_month
        )
        application_start = start.application[state]
        renewal_start = start.renewal[state]
        has_applications = application_start > 0
        has_renewals = renewal_start > 0
        partial_year = has_applications | has_renewals
        applies = p.applies & ~partial_year
        if not partial_year.any():
            return applies

        for month in period.get_subperiods(MONTH):
            applications = has_applications & (month.start.month >= application_start)
            renewals = has_renewals & (month.start.month >= renewal_start)
            if (applications | renewals).any():
                review = person("medicaid_community_engagement_review", month)
                applies |= (
                    applications & (review == review.possible_values.APPLICATION)
                ) | (renewals & (review == review.possible_values.RENEWAL))
        return applies
