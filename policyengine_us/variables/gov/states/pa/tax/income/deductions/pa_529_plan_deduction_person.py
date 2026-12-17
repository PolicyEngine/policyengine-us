from policyengine_us.model_api import *


class pa_529_plan_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania 529 plan contributions each taxpayer can deduct"
    unit = USD
    documentation = (
        "Each taxpayer's 529 plan contributions, up to the limit for each "
        "beneficiary. Spouses each have their own limit, even for the same "
        "beneficiary. The model records one total and a beneficiary count for "
        "each taxpayer, so it applies the limit to the total: a taxpayer who "
        "gives more than the limit to one beneficiary and less to another can "
        "deduct more than the law allows. A tax-unit amount entered directly, "
        "beyond what members' own entries add up to, is credited to the head. "
        "A dependent's contributions belong on the dependent's own return. The "
        "limit to the taxpayer's own income is in pa_529_plan_deduction_allowed."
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
        filer = person("is_tax_unit_head_or_spouse", period)
        is_head = person("is_tax_unit_head", period)
        contributions = person("investment_in_529_plan_indv", period)
        unit_total = person.tax_unit("investment_in_529_plan", period)
        members_total = person.tax_unit.project(person.tax_unit.sum(contributions))
        unattributed = max_(0, unit_total - members_total)
        beneficiaries = person("count_529_contribution_beneficiaries", period)
        # Beneficiaries entered for a member who contributes nothing describe
        # someone else's contributions; the head takes them, with any amount
        # entered only for the tax unit.
        spare = beneficiaries * (~filer & (contributions <= 0))
        spare_total = person.tax_unit.project(person.tax_unit.sum(spare))
        beneficiaries = beneficiaries + spare_total * is_head
        contributions = contributions + unattributed * is_head
        return min_(contributions, p.cap * beneficiaries) * filer
