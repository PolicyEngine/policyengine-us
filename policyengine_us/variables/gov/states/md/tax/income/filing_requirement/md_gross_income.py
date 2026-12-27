from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import section_911_gross_exclusion


class md_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland gross income for the filing requirement"
    unit = USD
    documentation = (
        "The income that Maryland compares with its minimum filing level: "
        "federal gross income without Social Security, plus foreign income "
        "excluded under IRC 911 and Maryland additions. A single filer who "
        "can be claimed as a dependent also takes off Maryland subtractions."
    )
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-805&enactments=false",
        # Instruction 1, steps a to d (PDF pages 9 and 10).
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=9",
        "https://www.law.cornell.edu/uscode/text/26/6012#c",
    )

    def formula(tax_unit, period, parameters):
        # § 10-805(a)(1) follows IRC 6012(a). For that test, IRC 6012(c)
        # counts foreign income that section 911 excludes.
        federal_gross_income = add(
            tax_unit, period, ["irs_gross_income"]
        ) + section_911_gross_exclusion(tax_unit, period)
        additions = tax_unit("md_total_additions", period)
        # § 10-805(a) tests income "after exclusion of Social Security and
        # railroad retirement benefits that are included in federal gross
        # income".
        social_security = add(tax_unit, period, ["taxable_social_security"])
        # § 10-805(b) also takes subtractions off a dependent's income. It
        # covers a dependent whom IRC 6012(a)(1)(A)(i) describes: unmarried,
        # and not a head of household or surviving spouse.
        filing_status = tax_unit("filing_status", period)
        dependent = tax_unit("head_is_dependent_elsewhere", period) & (
            filing_status == filing_status.possible_values.SINGLE
        )
        # Maryland subtractions already include Social Security.
        subtractions = where(
            dependent, tax_unit("md_total_subtractions", period), social_security
        )
        return federal_gross_income + additions - subtractions
