from policyengine_us.model_api import *


class is_medicaid_work_requirement_in_effect(Variable):
    value_type = bool
    entity = Person
    label = "Federal Medicaid work requirement in effect for the person"
    definition_period = YEAR
    documentation = (
        "Before nationwide implementation, the annual eligibility result "
        "reflects whether any reported application or renewal was subject to "
        "early enforcement. The annual Medicaid work requirement test uses "
        "representative monthly activity and income. Supply the result of "
        "an individual review of the applicable lookback period as "
        "medicaid_work_requirement_eligible when available."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        if p.applies:
            return True

        state = person.household("state_code", period)
        start = p.early_enforcement_start_month
        application_start = start.application[state]
        renewal_start = start.renewal[state]
        has_early_applications = application_start > 0
        has_early_renewals = renewal_start > 0
        if not (has_early_applications | has_early_renewals).any():
            return False

        applies = np.zeros(state.shape, dtype=bool)
        for month in period.get_subperiods(MONTH):
            applications = has_early_applications & (
                month.start.month >= application_start
            )
            renewals = has_early_renewals & (month.start.month >= renewal_start)
            if (applications | renewals).any():
                review = person("medicaid_community_engagement_review", month)
                applies |= (
                    applications & (review == review.possible_values.APPLICATION)
                ) | (renewals & (review == review.possible_values.RENEWAL))
        return applies
