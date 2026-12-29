from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import elects_section_911_exclusion


def meets_requirements_since_2021(tax_unit, period):
    # Use federal EITC eligibility, but replace demographic eligibility
    # with NM's rule and waive the federal identification requirement.
    investment_income_eligible = tax_unit("eitc_investment_income_eligible", period)
    demographic_eligible = tax_unit("nm_eitc_demographic_eligible", period)
    marital_eligible = tax_unit("eitc_marital_eligible", period)
    # NMSA 7-2-18.15 lifts only the identification number and age
    # requirements, so the federal bar on a filer who claims the foreign
    # earned income exclusion (IRC 32(c)(1)(C)) still applies.
    claims_section_911 = elects_section_911_exclusion(tax_unit, period)
    return (
        demographic_eligible
        & investment_income_eligible
        & marital_eligible
        & ~claims_section_911
    )


class nm_eitc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for New Mexico EITC"
    definition_period = YEAR
    reference = (
        # NMSA 1978, § 7-2-18.15, as enacted and amended.
        "https://www.nmlegis.gov/Sessions/08%20Special/final/HB0004.pdf#page=1",
        "https://www.nmlegis.gov/Sessions/19%20Regular/final/HB0006.pdf#page=40",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf",  # 7-2-18.15
        # HB 291 (2021), section 2: NMSA 7-2-18.15 excepts only the
        # identification number and age requirements.
        "https://www.nmlegis.gov/Sessions/21%20Regular/final/HB0291.pdf#page=5",
        # No EITC for an individual who claims the benefits of section 911.
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-C",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        # New Mexico applied the federal filer SSN requirement before 2021.
        eligible = meets_requirements_since_2021(tax_unit, period)
        filer_identification_eligible = tax_unit(
            "filer_meets_eitc_identification_requirements", period
        )
        return eligible & filer_identification_eligible

    def formula_2021(tax_unit, period, parameters):
        return meets_requirements_since_2021(tax_unit, period)
