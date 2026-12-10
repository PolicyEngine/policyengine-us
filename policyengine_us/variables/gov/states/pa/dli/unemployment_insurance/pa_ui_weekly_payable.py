from policyengine_us.model_api import *


class pa_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/using-the-uc-system/claimant-faqs/reduced-work-hours-faqs.html",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/using-the-uc-system/claimant-faqs/weekly-benefit-rate-faqs.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance
        wba = person("pa_ui_weekly_benefit_amount", period)
        allowance = person("pa_ui_dependent_allowance", period)
        reduced = np.floor((wba + allowance) * (1 - p.wba.solvency_reduction))
        earnings = np.ceil(max_(person("pa_ui_gross_weekly_earnings", period), 0))
        credit = np.ceil(max_(wba * p.partial.credit_rate, p.partial.minimum_credit))
        return np.floor(max_(reduced - max_(earnings - credit, 0), 0))
