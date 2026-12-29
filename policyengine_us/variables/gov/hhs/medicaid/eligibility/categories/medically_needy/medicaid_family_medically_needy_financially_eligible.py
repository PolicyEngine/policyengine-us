from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    schedules,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class medicaid_family_medically_needy_financially_eligible(Variable):
    entity = Person
    value_type = bool
    label = "Meets family Medicaid resource and non-spendable income limits"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.845",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
    )

    def formula(person, period, parameters):
        year = period.this_year
        size = person("medicaid_family_medically_needy_budget_size", period)
        assets = person("medicaid_family_medically_needy_resources", period)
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
            if code == "HI":
                ceiling = (
                    fpg(size, "HI", period, parameters) * p.gross_limit / MONTHS_IN_YEAR
                )
                ok = ok & (
                    person("medicaid_family_medically_needy_income", period) <= ceiling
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
                    person("medicaid_family_medically_needy_income", period)
                    > entry * fpl
                )
            if code == "KY":
                ok = ok & person("medicaid_family_medically_needy_retroactive", period)
            result = result | ok
        return result
