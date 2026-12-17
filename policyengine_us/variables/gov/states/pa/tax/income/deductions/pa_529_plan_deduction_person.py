from policyengine_us.model_api import *


class pa_529_plan_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania 529 plan contributions each taxpayer can deduct"
    unit = USD
    documentation = (
        "Each taxpayer's 529 plan contributions, up to the limit for each "
        "beneficiary. Spouses each have their own limit, even for the same "
        "beneficiary. A dependent's contributions belong on the dependent's "
        "own return. The limit to the taxpayer's own income comes after this "
        "amount, in pa_tax_deductions."
    )
    definition_period = YEAR
    reference = (
        # 72 P.S. 7303(a.7)(1): the limit for each designated beneficiary
        "https://www.legis.state.pa.us/WU01/LI/LI/US/PDF/1971/0/0002..PDF#page=124",
        # 2025 PA-40 IN: "A taxpayer and spouse each may deduct $19,000 per
        # beneficiary."
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.tax.income.deductions.plan_529
        contributions = person("investment_in_529_plan_indv", period)
        beneficiaries = person("count_529_contribution_beneficiaries", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        return min_(contributions, p.cap * beneficiaries) * filer
