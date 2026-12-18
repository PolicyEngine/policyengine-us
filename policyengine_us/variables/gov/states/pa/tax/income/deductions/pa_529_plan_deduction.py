from policyengine_us.model_api import *


class pa_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania deduction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue-pa.custhelp.com/app/answers/detail/a_id/2208/~/what-is-the-limit-on-a-deduction-to-a-529-plan",
        "https://www.pa529.com/faqs/",
        # PA-40 IN, pages 20-21
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.pa.tax.income.deductions.plan_529
        contributions = tax_unit("investment_in_529_plan", period)
        beneficiaries = add(
            tax_unit,
            period,
            ["count_529_contribution_beneficiaries"],
        )
        cap = p.cap * beneficiaries
        # Keep the pooled formula when a direct tax-unit input differs
        # from the sum of the individual contributions.
        pooled = min_(contributions, cap)
        by_person = tax_unit("pa_529_contributions_by_person", period)
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        allowed = person("pa_529_plan_deduction_indiv", period)
        # Other members' contributions remain subject to the pooled cap.
        individual = person("investment_in_529_plan_indv", period)
        separate = tax_unit.sum(where(filer, allowed, individual))
        return where(by_person, min_(separate, cap), pooled)
