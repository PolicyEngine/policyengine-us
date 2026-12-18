from policyengine_us.model_api import YEAR, Person, StateCode, Variable, where


class pa_529_beneficiary_count(Variable):
    value_type = int
    entity = Person
    label = "529 beneficiaries included on the Pennsylvania return"
    definition_period = YEAR
    reference = (
        # PA-40 IN, pages 4 and 20: minors file separately and each
        # contributor claims their own deduction.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=4",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        count = person("count_529_contribution_beneficiaries", period)
        by_person = person.tax_unit("pa_529_contributions_by_person", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        contributions = person("investment_in_529_plan_indv", period)
        # A contributing dependent's beneficiaries belong on their own
        # return. Keep every count when the contributor is unknown.
        return where(by_person & ~filer & (contributions > 0), 0, count)
