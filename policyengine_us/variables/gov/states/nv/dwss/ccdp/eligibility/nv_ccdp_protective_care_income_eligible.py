from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.ccdp.nv_ccdp_smi import (
    nv_ccdp_monthly_smi,
)


class nv_ccdp_protective_care_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Nevada CCDP income eligibility for a child in protective care"
    definition_period = MONTH
    defined_for = "nv_ccdp_eligible_child"
    reference = (
        # MS 216.4.3.1 and 216.4.4.1, PDF pages 43–44
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=43",
        # CC PT 06-25, PDF pages 1–3
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/CC_PT_06-25_ANNUAL_INCOME_CHANGES_10.02.2025.pdf#page=1",
    )

    def formula_2024_10_01(person, period, parameters):
        year = period.this_year
        in_protective_care = person("is_in_foster_care", period) | person(
            "receives_or_needs_protective_services", year
        )
        p = parameters(period).gov.states.nv.dwss.ccdp.income
        gross_income = add(person, year, p.countable_income.sources)
        child_support_paid = person("child_support_expense", year)
        monthly_income = max_(gross_income - child_support_paid, 0) / MONTHS_IN_YEAR

        # Use the one-person limit for each child in protective care.
        state = person.household("state_code_str", year)
        monthly_smi = nv_ccdp_monthly_smi(1, state, period, parameters)
        enrolled = person.spm_unit("nv_ccdp_enrolled", period)
        income_limit = monthly_smi * where(enrolled, p.smi_renewal, p.smi_intake)
        return in_protective_care & (monthly_income <= income_limit)
