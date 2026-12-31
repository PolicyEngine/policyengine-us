from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.states.pa.dhs.ssp._pa_ssp_own_countable_income import (
    pa_ssp_own_countable_income,
)


class is_pa_spouse_eligible_for_healthy_horizons(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania spouse meets the Healthy Horizons limits as one person"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/#m",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter140/s140.232.html",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ma/319_Healthy_Horizons/319_3_What_Is_the_Healthy_Horizons_Family.htm",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ma/319_Healthy_Horizons/319_5_Resources.htm",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ma/319_Healthy_Horizons/319_Appendix_A.htm",
    )
    documentation = """
    Whether a spouse who counts as an individual because of a care home
    (pa_ssp_spouse_is_individual) is within the income and resource limits for
    one person in Healthy Horizons, Pennsylvania's Medicaid group for older and
    disabled people. "When a couple ceases to live together, the agency must
    count only the income of the individual spouse" from the next month.
    """

    def formula(person, period, parameters):
        individual = person("pa_ssp_spouse_is_individual", period)
        if not np.any(individual):
            return individual
        year = period.this_year
        p = parameters(year).gov.hhs.medicaid.eligibility.categories.senior_or_disabled
        income = annual_input(
            person, period, "medicaid_optional_senior_or_disabled_countable_income"
        )
        if income is None:
            income = pa_ssp_own_countable_income(
                person,
                period,
                parameters,
                counts_in_kind_support=p.income.counts_in_kind_support.PA,
            )
        else:
            # Only entered amounts are in cents. Halving earnings can leave half cents.
            income = np.round(income.astype(float), 2)
        state_group = person.household("state_group_str", year)
        # 42 USC 1396a(m)(2)(A) caps income at the annual guideline.
        # Handbook 319 prints $1,305 a month in 2025, above $15,650 a year.
        guideline = fpg(1, state_group, year, parameters)
        income_limit = np.round(p.income.limit.individual.PA * guideline, 2)
        # Handbook 319.5: not eligible while resources "are more than the
        # resource limit", so an amount equal to the limit is within it.
        resources = np.round(person("ssi_countable_resources", year).astype(float), 2)
        return (
            individual
            & (income <= income_limit)
            & (resources <= p.assets.limit.individual.PA)
        )
