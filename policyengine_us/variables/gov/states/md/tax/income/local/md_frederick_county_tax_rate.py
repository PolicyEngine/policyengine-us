from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md._md_county_str import md_county_str


class md_frederick_county_tax_rate(Variable):
    value_type = float
    entity = TaxUnit
    label = "MD Frederick County local income tax rate"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=25"

    def formula(tax_unit, period, parameters):
        county = md_county_str(tax_unit.household, period)
        is_frederick = county == "FREDERICK_COUNTY_MD"

        filing_status = tax_unit("filing_status", period)
        filing_statuses = filing_status.possible_values
        taxable_income = tax_unit("md_taxable_income", period)

        p = parameters(period).gov.local.md.frederick_county.tax.income

        # Frederick County uses fixed-rate-by-bracket (NOT marginal rates):
        # the entire income is taxed at the single rate for its bracket.
        single_rate = p.single.calc(taxable_income, right=True)
        joint_rate = p.joint.calc(taxable_income, right=True)
        separate_rate = p.separate.calc(taxable_income, right=True)
        head_of_household_rate = p.head_of_household.calc(taxable_income, right=True)
        surviving_spouse_rate = p.surviving_spouse.calc(taxable_income, right=True)

        rate = select(
            [
                filing_status == filing_statuses.SINGLE,
                filing_status == filing_statuses.JOINT,
                filing_status == filing_statuses.SEPARATE,
                filing_status == filing_statuses.HEAD_OF_HOUSEHOLD,
                filing_status == filing_statuses.SURVIVING_SPOUSE,
            ],
            [
                single_rate,
                joint_rate,
                separate_rate,
                head_of_household_rate,
                surviving_spouse_rate,
            ],
        )

        return where(is_frederick, rate, 0)
