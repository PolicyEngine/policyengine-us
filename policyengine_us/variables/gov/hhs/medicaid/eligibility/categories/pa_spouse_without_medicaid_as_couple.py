from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_pa_ssp_only_for_medicaid import (
    pa_ssp_only_gross_income_eligible,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.meets_medically_needy_limits_without_part_b_premium import (
    meets_limits_without_premium,
)


class pa_spouse_without_medicaid_as_couple(Variable):
    value_type = bool
    entity = Person
    label = "Pennsylvania spouse has no aged or disabled Medicaid in this month"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
    )
    documentation = """
    Whether a spouse gets Medicaid for older and disabled people only in other
    months of the year, when a care home makes them count as an individual
    (pa_ssp_spouse_is_individual). The model decides that Medicaid by year. In
    the months of the couple it doesn't close the Qualifying Individual program,
    which leaves out people who are "otherwise eligible for medical assistance".
    """

    def formula(person, period, parameters):
        year = period.this_year
        individual = person("pa_ssp_spouse_is_individual", period)
        in_some_month = any_month(person, year, ["pa_ssp_spouse_is_individual"])
        couple_month = in_some_month & ~individual
        if not np.any(couple_month):
            return couple_month
        healthy_horizons = person(
            "is_optional_senior_or_disabled_income_eligible", year
        ) & person("is_optional_senior_or_disabled_asset_eligible", year)
        medically_needy = meets_limits_without_premium(
            person, year, parameters, couple_only=True
        )
        supplement = person(
            "is_pa_ssp_payable_for_medicaid", period
        ) & pa_ssp_only_gross_income_eligible(person, year, parameters)
        return couple_month & ~healthy_horizons & ~medically_needy & ~supplement
