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
        "each person, so it applies the limit to the total: a taxpayer who "
        "gives more than the limit to one beneficiary and less to another can "
        "deduct more than the law allows. A taxpayer's own beneficiaries "
        "count only with their own contributions; otherwise the taxpayer "
        "counts the beneficiaries entered for every member who contributes "
        "nothing. A tax-unit amount entered directly, beyond what members' own "
        "entries add up to, is shared between the spouses as "
        "pa_taxable_income_share sets out. A dependent's contributions belong "
        "on the dependent's own return. The limit to the taxpayer's own income "
        "is in pa_529_plan_deduction_allowed."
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
        tax_unit = person.tax_unit
        filer = person("is_tax_unit_head_or_spouse", period)
        own = person("investment_in_529_plan_indv", period)
        unit_total = tax_unit("investment_in_529_plan", period)
        members_total = tax_unit.project(tax_unit.sum(own))
        # An amount entered only for the tax unit is shared between the
        # spouses as their Pennsylvania taxable income is.
        unowned = max_(0, unit_total - members_total)
        share = person("pa_taxable_income_share", period)
        contributions = own + unowned * share
        count = person("count_529_contribution_beneficiaries", period)
        # Beneficiaries entered for a member who contributes nothing go with
        # contributions entered for someone else. Each spouse has a limit for
        # every beneficiary, so each spouse without both contributions and
        # beneficiaries of their own counts all of these.
        unmatched = tax_unit.project(tax_unit.sum(count * (own <= 0)))
        beneficiaries = where((own > 0) & (count > 0), count, unmatched)
        return min_(contributions, p.cap * beneficiaries) * filer
