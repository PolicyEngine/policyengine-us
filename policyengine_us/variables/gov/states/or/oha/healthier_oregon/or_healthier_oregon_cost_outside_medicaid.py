from policyengine_us.model_api import *


class or_healthier_oregon_cost_outside_medicaid(Variable):
    value_type = float
    entity = Person
    label = "Oregon Healthier Oregon benefit cost not counted in Medicaid"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        # Subsections (2) and (4): one program of medical assistance.
        "https://oregon.public.law/statutes/ors_414.231",
        # "full OHP benefits ... no matter their immigration status"
        "https://www.oregon.gov/oha/hsd/ohp/pages/healthier-oregon.aspx",
    )
    documentation = (
        "The Healthier Oregon cost that household health totals add. A person "
        "has one Oregon Health Plan coverage. medicaid_cost already counts it "
        "for undocumented residents, whom "
        "gov.hhs.medicaid.eligibility.undocumented_immigrant includes from the "
        "July 2023 expansion on, so this is zero wherever medicaid_cost is "
        "positive. It keeps the cost of people whom only Healthier Oregon "
        "covers, such as adults with DACA."
    )

    def formula(person, period, parameters):
        counted_in_medicaid = person("medicaid_cost", period) > 0
        cost = person("or_healthier_oregon_cost", period)
        return where(counted_in_medicaid, 0, cost)
