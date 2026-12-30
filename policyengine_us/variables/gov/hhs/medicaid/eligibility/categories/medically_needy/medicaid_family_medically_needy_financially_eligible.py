from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_budget_size import (
    medicaid_family_medically_needy_budget_size,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_income import (
    medicaid_family_medically_needy_income,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.medicaid_family_medically_needy_resources import (
    medicaid_family_medically_needy_resources,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    budget_value,
    listed,
    schedules,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_monthly import (
    current_medicaid_household_income,
)


def peachcare_before_spenddown(person, period, parameters, p):
    """Screen PeachCare before Medicaid enrollment can disqualify the child."""
    year = period.this_year
    chip = parameters(period).gov.hhs.chip
    disqualifying = [
        source
        for source in chip.disqualifying_health_coverage
        if source != "medicaid_enrolled"
    ]
    # Applicants within ordinary child Medicaid are handled by that
    # pathway in the final category selection, not PeachCare.
    regular = any_(
        person,
        year,
        [
            "is_infant_for_medicaid",
            "is_young_child_for_medicaid",
            "is_older_child_for_medicaid",
        ],
    )
    # Appendix A2 changes in March. Its Plus 5% column already includes
    # the applicable disregard, and the printed dollars control.
    size = person("chip_household_size", year)
    limit = listed(p.peachcare_limit, size, p.peachcare_increment)
    income = current_medicaid_household_income(person, period)
    retroactive = person("medicaid_family_medically_needy_retroactive", period)
    return (
        (person("age_in_month", period) < chip.child.max_age)
        & ~regular
        & person("is_chip_immigration_status_eligible", year)
        & ~retroactive
        & (np.round(income, 2) <= limit)
        & (add(person, year, disqualifying) == 0)
    )


class medicaid_family_medically_needy_financially_eligible(Variable):
    entity = Person
    value_type = bool
    label = "Meets family Medicaid resource and non-spendable income limits"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.845",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2194/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2196/",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
    )

    def formula(person, period, parameters):
        year = period.this_year
        size = budget_value(
            person, period, parameters, medicaid_family_medically_needy_budget_size
        )
        assets = budget_value(
            person, period, parameters, medicaid_family_medically_needy_resources
        )
        age = person("age_in_month", period)
        pregnant = person("is_pregnant", year)
        categories = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
        state = person.household("state_code_str", year)
        child = age < categories.child.age_limit[state]
        result = np.zeros(person.count, dtype=bool)
        for code, mask, p in schedules(person, period, parameters):
            ok = mask.copy()
            if "resources" in p:
                n = min_(size, p.resource_size_cap) if code == "CA" else size
                one, two, extra = p.resources
                limit = where(n == 1, one, two + extra * max_(n - 2, 0))
                exempt = np.zeros(person.count, dtype=bool)
                if code == "IA":
                    exempt = child
                if code == "MI":
                    exempt = pregnant
                if code == "MN":
                    exempt = child | pregnant
                if code == "WA":
                    exempt = pregnant | (age < p.exempt_age)
                ok = ok & (exempt | (assets <= limit))
            if code == "GA":
                ok = ok & ~peachcare_before_spenddown(person, period, parameters, p)
            if code == "HI":
                ceiling = (
                    fpg(size, "HI", period, parameters) * p.gross_limit / MONTHS_IN_YEAR
                )
                ok = ok & (
                    budget_value(
                        person,
                        period,
                        parameters,
                        medicaid_family_medically_needy_income,
                    )
                    <= ceiling
                )
            if code == "WI":
                lag = period.start.month < p.guideline_month
                fpl = (
                    fpg(size, "CONTIGUOUS_US", period, parameters, year_lag=lag)
                    / MONTHS_IN_YEAR
                )
                special = child & person(
                    "wi_medicaid_child_denied_due_to_employer_coverage", period
                )
                entry = where(special, p.insured_child_rate, p.entry_rate)
                ok = ok & (
                    budget_value(
                        person,
                        period,
                        parameters,
                        medicaid_family_medically_needy_income,
                    )
                    > entry * fpl
                )
            if code == "KY":
                ok = ok & person("medicaid_family_medically_needy_retroactive", period)
            result = result | ok
        return result
