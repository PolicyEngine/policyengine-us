from policyengine_us.model_api import *


class md_must_file(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Must file a Maryland income tax return"
    documentation = (
        "Whether Maryland gross income exceeds the minimum filing level, or "
        "federal law would require a return without Social Security. "
        "Someone who does not have to file is not liable for State or county "
        "income tax, but may file to claim refundable credits. "
        "Self-employment does not change the level. The separate federal duty "
        "to file with $400 of net self-employment earnings is in IRC 6017, "
        "and Maryland law cites only IRC 6012(a)."
    )
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-805&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-809&enactments=false",
        "https://www.law.cornell.edu/uscode/text/26/6012#a",
    )

    def formula(tax_unit, period, parameters):
        # § 10-805(a)(2) and (b)(1): gross income with Maryland modifications
        # "exceeds" the level. Gross income is a 32-bit total with Social
        # Security taken back out, so compare it to the cent.
        excess = tax_unit("md_gross_income", period) - tax_unit(
            "md_minimum_filing_level", period
        )
        exceeds_level = np.round(excess, 2) > 0
        # § 10-805(a)(1): or the resident "would be required to file a federal
        # income tax return under § 6012(a)" after leaving out Social Security.
        # The federal test counts taxable Social Security, so it answers this
        # only for filers with none. The rest have only the test above.
        federal_return_due = tax_unit(
            "tax_unit_is_required_to_file_under_section_6012", period
        ) & (add(tax_unit, period, ["taxable_social_security"]) == 0)
        # § 10-805(b) alone covers a single filer who can be claimed as a
        # dependent.
        filing_status = tax_unit("filing_status", period)
        dependent = tax_unit("head_is_dependent_elsewhere", period) & (
            filing_status == filing_status.possible_values.SINGLE
        )
        return exceeds_level | (federal_return_due & ~dependent)
