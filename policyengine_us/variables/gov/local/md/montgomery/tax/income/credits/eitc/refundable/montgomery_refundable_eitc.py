from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md._md_county_str import md_county_str


class md_montgomery_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montgomery County, Maryland EITC"
    unit = USD
    definition_period = YEAR
    reference = "https://www2.montgomerycountymd.gov/mcgportalapps/Press_Detail.aspx?Item_ID=44684"
    defined_for = StateCode.MD

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.local.md.montgomery_county.tax.income.credits.eitc.refundable

        # Check whether unit is in montgomery county
        county = md_county_str(tax_unit.household, period)
        in_montgomery = county == "MONTGOMERY_COUNTY_MD"

        # state EITC
        state_refundable_eitc = tax_unit("md_refundable_eitc", period)

        # apply county match
        return state_refundable_eitc * p.match * in_montgomery
