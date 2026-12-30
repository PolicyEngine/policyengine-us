from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.pa.dhs.ssp._pa_ssp_own_countable_income import (
    pa_ssp_own_countable_income,
)


class is_pa_spouse_within_medically_needy_limits(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania spouse meets the medically needy limits as one person"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
        # 55 Pa. Code 178.91(c) and Appendix A
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter178/chap178toc.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.110.html",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ma/369_Determining_Eligibility_for_MNO/369_Appendix_A.htm",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ma/361_MNO_Deductions/361_5_Medical_Expense_Deductions.htm",
    )
    documentation = """
    Whether a spouse who counts as an individual because of a care home
    (pa_ssp_spouse_is_individual) is within the income and resource limits for
    one person in Medicaid's medically needy group. Only the spouse's own
    medical costs come off the income: 55 Pa. Code 181.14(d) deducts costs that
    are "the legal obligation of the applicant/recipient".
    """

    def formula(person, period, parameters):
        return pa_spouse_within_medically_needy_limits(person, period, parameters)


def pa_spouse_within_medically_needy_limits(
    person,
    period,
    parameters,
    spouse_costs=False,
    premium_removed=None,
    *,
    before_bills=False,
):
    """The one-person test for a month. With spouse_costs, it also deducts the
    other spouse's costs, unless each spouse's deductible costs are entered.
    With premium_removed, the standard Part B premium doesn't come off the
    income, because the state would pay it. With before_bills, no medical
    expenses reduce income, including expenses supplied as inputs.
    """
    individual = person("pa_ssp_spouse_is_individual", period)
    if not np.any(individual):
        return individual
    year = period.this_year
    p = parameters(year).gov.hhs
    limit = p.medicaid.eligibility.categories.medically_needy.limit
    income = pa_ssp_own_countable_income(person, period, parameters)

    name = "medicaid_medically_needy_medical_expenses"
    medical_expenses = (
        np.zeros_like(income) if before_bills else annual_input(person, period, name)
    )
    if medical_expenses is None:
        # These costs hold the Part B premium only if no Medicare Savings
        # Program pays it. Those programs decide by month. Count the premium
        # as for one person: a program pays it below 135% of the annual
        # poverty guideline, as in is_qi_eligible. Its resource limit is above
        # the one used here.
        state_group = person.household("state_group_str", year)
        program_rate = p.medicare.savings_programs.eligibility.income.qi.fpl_limit
        program_limit = np.round(
            program_rate * fpg(1, state_group, year, parameters), 2
        )
        program_pays = (income < program_limit) & person(
            "is_federal_medicaid_immigration_status_eligible", year
        )
        if premium_removed is not None:
            program_pays = np.ones_like(program_pays)
        own_premium = person("medicare_part_b_enrolled", year) * max_(
            person("gross_medicare_part_b_premium", year)
            - program_pays * person("base_part_b_premium", year),
            0,
        )
        counted_premium = person("medicare_part_b_premium_before_buy_in", year)
        premium = "medicaid_eligibility_health_insurance_premiums"
        premium_entered = (person("health_insurance_premiums", year) != 0) | (
            annual_input(person, period, premium) is not None
        )
        entered_part = 0 if premium_removed is None else -premium_removed
        medical_expenses = person(name, year).astype(float) + where(
            premium_entered, entered_part, own_premium - counted_premium
        )
        if spouse_costs:
            medical_expenses = _ssi_couple_total(person, year, medical_expenses)
    elif spouse_costs:
        return np.zeros_like(individual)
    elif premium_removed is not None:
        medical_expenses = medical_expenses - premium_removed

    # Countable income can hold half cents.
    income_left = np.round(income - np.round(medical_expenses.astype(float), 2), 3)
    resources = np.round(person("ssi_countable_resources", year).astype(float), 2)
    return (
        individual
        & (income_left <= limit.income.individual.PA * MONTHS_IN_YEAR)
        & (resources <= limit.assets.individual.PA)
    )
