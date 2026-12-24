from policyengine_us.model_api import *


class md_flat_rate_county_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "MD flat rate county local income tax"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=25"

    def formula(tax_unit, period, parameters):
        county = tax_unit.household("county_str", period)
        taxable_income = tax_unit("md_taxable_income", period)

        # Guard against non-MD counties in microsimulation
        # defined_for masks results but doesn't prevent formula execution
        in_md = tax_unit.household("state_code_str", period) == "MD"
        # Fall back to a default MD county when the county is unknown/unmapped
        # (County.UNKNOWN is the default), since gov.local.md.flat_rate has no
        # UNKNOWN key and would otherwise raise ParameterNotFoundError. The
        # non-MD path already falls back to the same default county.
        safe_county = where(in_md & (county != "UNKNOWN"), county, "ALLEGANY_COUNTY_MD")

        p = parameters(period).gov.local.md
        flat_rate = p.flat_rate[safe_county]

        # Progressive counties should not use flat rate. Montgomery County's
        # graduated schedule replaces its flat rate once it has nonzero rates.
        is_anne_arundel = county == "ANNE_ARUNDEL_COUNTY_MD"
        is_frederick = county == "FREDERICK_COUNTY_MD"
        montgomery_is_graduated = any(p.montgomery_county.tax.income.rates.rates)
        is_montgomery = county == "MONTGOMERY_COUNTY_MD"
        is_progressive_county = (
            is_anne_arundel | is_frederick | (is_montgomery & montgomery_is_graduated)
        )

        flat_rate_tax = flat_rate * taxable_income

        return where(is_progressive_county, 0, flat_rate_tax)
