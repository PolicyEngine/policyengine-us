from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md._md_county_str import md_county_str


class md_montgomery_county_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "MD Montgomery County graduated local income tax"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = "https://apps.montgomerycountymd.gov/ccllims/DownloadFilePage?FileName=12808_1_26787_Resolution_20-1121_Adopted_20260513.pdf#page=2"

    def formula(tax_unit, period, parameters):
        county = md_county_str(tax_unit.household, period)
        is_montgomery = county == "MONTGOMERY_COUNTY_MD"
        taxable_income = tax_unit("md_taxable_income", period)

        # One marginal schedule covers every filing status. Its rates are zero
        # in years when md_flat_rate_county_tax carries the county's tax.
        p = parameters(period).gov.local.md.montgomery_county.tax.income
        return where(is_montgomery, p.rates.calc(taxable_income), 0)
