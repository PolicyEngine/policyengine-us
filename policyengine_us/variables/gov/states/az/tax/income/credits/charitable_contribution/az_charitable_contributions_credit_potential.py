from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import entered_values


class az_charitable_contributions_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona charitable contributions credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/43/01088.htm",
        "https://azdor.gov/forms/tax-credits-forms/credit-contributions-qualifying-charitable-organizations",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.az.tax.income.credits.charitable_contribution.ceiling
        charitable_contributions = tax_unit(
            "az_charitable_contributions_to_qualifying_charitable_organizations",
            period,
        )
        foster_care_contributions = tax_unit(
            "az_charitable_contributions_to_qualifying_foster_care_organizations",
            period,
        )
        filing_status = tax_unit("az_filing_status", period)
        # A partial Arizona input fills the other returns with SINGLE.
        entries = entered_values(tax_unit, "az_filing_status", period)
        if entries and 0 < entries.count(None) < len(entries):
            federal = tax_unit("filing_status", period).decode_to_str()
            fallback = where(
                federal == "SURVIVING_SPOUSE", "HEAD_OF_HOUSEHOLD", federal
            )
            missing = np.array([entry is None for entry in entries])
            filing_status = filing_status.possible_values.encode(
                where(missing, fallback, filing_status.decode_to_str())
            )
        capped_charitable_contributions = min_(
            charitable_contributions, p.qualifying_organization[filing_status]
        )
        foster_limit = p.qualifying_foster[filing_status]
        if period.start.year == 2015:
            # Form 321 lines 2-8 count ordinary gifts against the combined
            # ceiling for single, head of household and joint returns.
            separate = filing_status == filing_status.possible_values.SEPARATE
            foster_limit = where(
                separate, foster_limit, foster_limit - capped_charitable_contributions
            )
        capped_foster_care_contributions = min_(foster_care_contributions, foster_limit)
        return capped_charitable_contributions + capped_foster_care_contributions
