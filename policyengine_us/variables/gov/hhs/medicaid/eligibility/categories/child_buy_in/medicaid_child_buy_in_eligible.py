from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.child_buy_in._child_budget import (
    guidelines,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)


class medicaid_child_buy_in_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets monthly Medicaid child disability buy-in requirements"
    documentation = (
        "Initial screen before continuous eligibility and priority for other "
        "Medicaid groups. SSI financial "
        "eligibility and work are not required. Enter a child-specific SSI medical "
        "finding and report employer coverage when required."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#cc",
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-107",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-111",
    )

    def formula_2026(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_buy_in
        state = person.household("state_code_str", year)
        age = person("monthly_age", period)
        birthday = (
            ((state == "ND") | (state == "TX"))
            & (age == p.age_limit)
            & person("medicaid_child_buy_in_turns_19", period)
        )
        candidate = ((age < p.age_limit) | birthday) & person("is_ssi_disabled", year)
        if not candidate.any():
            return False
        required = (
            person("medicaid_child_buy_in_employer_share", period) >= p.employer_share
        )
        candidate &= ~required | person("medicaid_child_buy_in_insured", period)
        candidate &= person("medicaid_child_buy_in_other_requirements_met", period)
        candidate &= person("is_medicaid_immigration_status_eligible", year)
        if ((state == "TX") & candidate).any():
            married = medicaid_established_spouse_indices(person, year) >= 0
            candidate &= (state != "TX") | ~(
                married | person("is_incarcerated", period)
            )
        if ((state == "CO") & candidate).any():
            working = person("medicaid_worker_buy_in_earnings", period) > 0
            candidate &= (state != "CO") | (age < p.CO.work_age) | ~working
        if not candidate.any():
            return False
        size = person("medicaid_child_buy_in_family_size", period)
        income = person("medicaid_child_buy_in_income", period)
        eligible = person.filled_array(False)
        for code in ("CO", "IA", "LA", "ND", "TX"):
            mask = (state == code) & candidate
            if not mask.any():
                continue
            schedule = p[code]
            limit = (
                guidelines(size, schedule, period, parameters) * schedule.income_limit
            )
            if code in ("IA", "ND"):
                limit = np.ceil(limit)
            eligible |= mask & (size > 0) & (income >= 0) & (income <= limit)
        return eligible
