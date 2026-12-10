from policyengine_us.model_api import *


class nm_eitc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for New Mexico EITC"
    definition_period = YEAR
    reference = (
        # NMSA 1978, § 7-2-18.15, as enacted and amended.
        "https://www.nmlegis.gov/Sessions/08%20Special/final/HB0004.pdf#page=1",
        "https://www.nmlegis.gov/Sessions/19%20Regular/final/HB0006.pdf#page=40",
        "https://www.nmlegis.gov/Sessions/21%20Regular/final/HB0291.pdf#page=5",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        # New Mexico applied the federal filer SSN requirement before 2021.
        eligible = nm_eitc_eligible.formula_2021(tax_unit, period, parameters)
        filer_identification_eligible = tax_unit(
            "filer_meets_eitc_identification_requirements", period
        )
        return eligible & filer_identification_eligible

    def formula_2021(tax_unit, period, parameters):
        # Use federal EITC eligibility, but replace demographic eligibility
        # with NM's rule and waive the federal identification requirement.
        investment_income_eligible = tax_unit("eitc_investment_income_eligible", period)
        demographic_eligible = tax_unit("nm_eitc_demographic_eligible", period)
        marital_eligible = tax_unit("eitc_marital_eligible", period)
        return demographic_eligible & investment_income_eligible & marital_eligible
