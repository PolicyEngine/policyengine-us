from policyengine_us.model_api import *


class co_adult_financial_medicaid_renewal_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.CO
    label = "First enforceable Medicaid renewal showing prior Colorado coverage"
    unit = "month"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=78",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=95",
        "https://www.healthfirstcolorado.gov/are-work-requirements-still-starting-january-1-2027-i-heard-there-was-a-delay/",
    )

    def formula_2027(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.work_requirements
        start = p.delayed_enforcement_start_month.renewal.CO
        first = np.zeros(person.count, dtype=int)
        # A renewal evidences earlier enrollment. An intervening application
        # makes continuous coverage from January uncertain. Reviews during
        # the hold-harmless period cannot end coverage for failing to work.
        pending = person("takes_up_medicaid_if_eligible", period)
        for month in period.get_subperiods(MONTH):
            review = person("medicaid_community_engagement_review", month)
            kinds = review.possible_values
            pending = pending & (review != kinds.APPLICATION)
            if month.start.month >= start:
                renewal = pending & (review == kinds.RENEWAL)
                first = where(renewal, month.start.month, first)
                pending = pending & ~renewal
        return first
