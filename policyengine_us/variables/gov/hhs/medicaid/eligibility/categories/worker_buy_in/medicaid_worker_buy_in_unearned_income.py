from policyengine_us.model_api import *


class medicaid_worker_buy_in_unearned_income(Variable):
    entity = Person
    value_type = float
    label = "Monthly unearned income considered for Medicaid worker buy-in"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Report the state amount before the general exclusion. Unspecified "
        "months use annual SSI-source income divided by twelve."
    )
    reference = (
        "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work",
        "https://prod-dphhs.mt.gov/assets/hcsd/mamanual/ABD201.6.pdf#page=2",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=14",
        "https://www.revisor.mn.gov/statutes/2026/cite/256B.057#stat.256B.057.9",
    )

    def formula(person, period, parameters):
        income = person("ssi_unearned_income", period)
        montana = person.household("state_code", period.this_year) == StateCode.MT
        if montana.any():
            partnership = person("partnership_self_employment_net_earnings", period)
            income = income + where(montana, max_(partnership, 0), 0)
        state = person.household("state_code_str", period.this_year)
        if np.isin(state, ["IA", "MN"]).any():
            p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in
            month = period.start.month
            disregard = ((state == "IA") & (month < p.IA.cola_count_month)) | (
                (state == "MN") & (month < p.MN.fpl_month)
            )
            cola = person("medicaid_worker_buy_in_social_security_cola", period)
            income = income - where(disregard, max_(cola, 0), 0)
        return max_(income, 0)
