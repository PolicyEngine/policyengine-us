from policyengine_us.model_api import *


class nm_eitc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for New Mexico EITC"
    definition_period = YEAR
    reference = "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf"  # 7-2-18.15
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        # Use federal EITC eligibility, but replace demographic eligibility
        # with NM version.
        investment_income_eligible = tax_unit("eitc_investment_income_eligible", period)
        demographic_eligible = tax_unit("nm_eitc_demographic_eligible", period)
        marital_eligible = tax_unit("eitc_marital_eligible", period)
        eligible = demographic_eligible & investment_income_eligible & marital_eligible
        p = parameters(period).gov.states.nm.tax.income.credits.eitc.eligibility
        if p.filer_ssn_required:
            # The card check assumes timely issuance and inclusion on the return.
            person = tax_unit.members
            is_filer = person("is_tax_unit_head_or_spouse", period)
            unrestricted_filer = is_filer & person(
                "nm_eitc_has_unrestricted_ssn", period
            )
            has_valid_ssn = (
                person("meets_eitc_identification_requirements", period)
                | unrestricted_filer
            )
            filer_identification_eligible = where(
                tax_unit.any(unrestricted_filer),
                ~tax_unit.any(is_filer & ~has_valid_ssn),
                tax_unit("filer_meets_eitc_identification_requirements", period),
            )
            return eligible & filer_identification_eligible
        return eligible
