from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def use_individual_contributions(tax_unit, period):
    """Identify returns whose 529 payments can be attributed to filers."""
    if not has_input_for_period(tax_unit.simulation, "investment_in_529_plan", period):
        return np.ones(tax_unit.count, dtype=bool)
    if period.start.year < 2021:
        return np.zeros(tax_unit.count, dtype=bool)

    person = tax_unit.members
    count = tax_unit.sum(person("count_529_contribution_beneficiaries", period))
    total = tax_unit("investment_in_529_plan", period)
    dependent = person("is_tax_unit_dependent", period)
    # Recover whole cents before summing. The total may include dependents.
    payments = person("investment_in_529_plan_indv", period)
    cents = np.rint(payments.astype(np.float64) * 100)
    filer_cents = tax_unit.sum(cents * ~dependent)
    total_cents = np.rint(total.astype(np.float64) * 100)
    matches = (total_cents == filer_cents) | (total_cents == tax_unit.sum(cents))
    # A total entered on another return also fills this return with zero.
    # A zero entered on this return stays its total.
    blank = (total == 0) & ~reported(tax_unit, "investment_in_529_plan", period)
    return blank | ((count == 0) & (filer_cents > 0) & matches)


class pa_529_plan_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania 529 deduction by contributor before the income limit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20"
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        if has_input_for_period(person.simulation, "pa_529_plan_deduction", period):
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
        tax_unit = person.tax_unit.reference_entity
        individual = tax_unit.project(use_individual_contributions(tax_unit, period))
        return min_(contributions, p.cap * beneficiaries) * ~dependent * individual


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
            pooled = min_(total, p.cap * count)
            individual = use_individual_contributions(tax_unit, period)
            if not np.any(individual):
                return pooled
            return where(
                individual,
                tax_unit_non_dep_add(
                    tax_unit, period, ["pa_529_plan_deduction_person"]
                ),
                pooled,
            )

        # The per-contributor cap applies even when line 9 cannot be split.
        return tax_unit_non_dep_add(tax_unit, period, ["pa_529_plan_deduction_person"])
