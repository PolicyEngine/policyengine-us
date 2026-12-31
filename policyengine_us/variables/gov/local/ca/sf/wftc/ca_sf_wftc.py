from policyengine_us.model_api import *


class ca_sf_wftc(Variable):
    value_type = float
    entity = TaxUnit
    label = "San Francisco Working Families Tax Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.sf.gov/news--san-francisco-launches-free-tax-preparation-assistance-and-local-tax-credit-program-and",
        # Step 1 of the instructions lists the eligibility criteria.
        "https://www.sfhsa.org/sites/default/files/media/document/2025-01/form_wfc_ty24_english_1.24.25.pdf#page=4",
        "https://itep.org/three-local-eitcs-boosting-family-incomes-at-tax-time/",
    )
    defined_for = StateCode.CA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.local.ca.sf.wftc
        county = tax_unit.household("county_str", period)
        in_sf = county == "SAN_FRANCISCO_COUNTY_CA"
        # Criterion 2: the filer claims and qualifies for the federal EITC, or
        # the CalEITC when filing with an ITIN. The credit amounts also apply
        # the income limits (criterion 1), which `eitc_eligible` does not.
        claims_eitc = tax_unit("eitc", period) > 0
        claims_ca_eitc = tax_unit("ca_eitc", period) > 0
        # Criterion 4: at least one qualifying dependent child under 19, under
        # 24 and a full-time student, or permanently and totally disabled.
        person = tax_unit.members
        has_child = tax_unit.any(person("is_eitc_qualifying_child", period))
        return p.amount * (in_sf & has_child & (claims_eitc | claims_ca_eitc))
