from policyengine_us.model_api import *


class pa_529_plan_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania 529 deduction by contributor before the income limit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20"
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        simulation = person.simulation
        if has_input_for_period(simulation, "pa_529_plan_deduction", period):
            return 0

        p = parameters(period).gov.states.pa.tax.income.deductions.plan_529
        contributions = person("investment_in_529_plan_indv", period)
        count = person("count_529_contribution_beneficiaries", period)
        # A shared beneficiary may be counted once on either spouse or
        # a dependent. Prefer the contributor's own count when supplied.
        beneficiaries = where(count > 0, count, person.tax_unit.sum(count))
        # A contribution has at least one beneficiary even if the count is blank.
        if period.start.year >= 2021:
            beneficiaries = max_(beneficiaries, 1)
        dependent = person("is_tax_unit_dependent", period)
        deduction = min_(contributions, p.cap * beneficiaries) * ~dependent
        if not has_input_for_period(simulation, "investment_in_529_plan", period):
            return deduction
        # With a count, a return-level amount replaces the individual entries,
        # even if the two totals match. Without one, the entries still show who
        # paid, unless they add up to more. Core stores 0 for a return without
        # an amount when another return in the simulation has one.
        total = person.tax_unit("investment_in_529_plan", period)
        more = np.round(person.tax_unit.sum(contributions) - total, 2) > 0
        replaced = (person.tax_unit.sum(count) > 0) | (more & (total > 0))
        return where(replaced, 0, deduction)


class pa_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania deduction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue-pa.custhelp.com/app/answers/detail/a_id/2208/~/what-is-the-limit-on-a-deduction-to-a-529-plan",
        "https://www.pa529.com/faqs/",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        if has_input_for_period(tax_unit.simulation, "investment_in_529_plan", period):
            p = parameters(period).gov.states.pa.tax.income.deductions.plan_529
            members = tax_unit.members
            count = tax_unit.sum(
                members("count_529_contribution_beneficiaries", period)
            )
            total = tax_unit("investment_in_529_plan", period)
            if period.start.year >= 2021:
                # With a blank count, exclude dependents' own contributions.
                dependent = members("is_tax_unit_dependent", period)
                dependent_total = tax_unit.sum(
                    members("investment_in_529_plan_indv", period) * dependent
                )
                total = where(count > 0, total, max_(total - dependent_total, 0))
                count = max_(count, 1)
            by_filer = tax_unit_non_dep_add(
                tax_unit, period, ["pa_529_plan_deduction_person"]
            )
            return max_(min_(total, p.cap * count), by_filer)

        # The per-contributor cap applies even when line 9 cannot be split.
        return tax_unit_non_dep_add(tax_unit, period, ["pa_529_plan_deduction_person"])
