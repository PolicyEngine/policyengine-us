from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import has_eitc_qualifying_child


class md_married_or_has_child_refundable_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Maryland refundable EITC for filers who are married or have qualifying child"
    )
    unit = USD
    definition_period = YEAR
    reference = "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2021.pdf#page=23"
    defined_for = StateCode.MD

    def formula(tax_unit, period, parameters):
        # Limited to filers who are married or have child
        does_not_qualify_for_unmarried_childless_eitc = ~tax_unit(
            "md_qualifies_for_unmarried_childless_eitc", period
        )

        # Childless filers who fail only the federal minimum-age test may still
        # claim the Maryland credit, computed on a pro forma federal EITC that
        # disregards the § 32 minimum-age requirement (2025 Resident Booklet,
        # Instruction 18). With-child filers face no federal age test. From
        # 2020 both paths disregard the § 32(m) limitation (§ 10-704(c)(1)(i),
        # (c)(2)(iii), (c)(3)(i)2), so an ITIN filer, spouse or child counts.
        childless = ~has_eitc_qualifying_child(tax_unit, period)
        federal_eitc = where(
            childless,
            tax_unit("federal_eitc_without_age_minimum", period),
            tax_unit("md_federal_eitc_without_ssn_requirement", period),
        )
        md_tax = tax_unit("md_income_tax_before_credits", period)
        p = parameters(
            period
        ).gov.states.md.tax.income.credits.eitc.refundable.married_or_has_child

        total_refundable_eitc_amount = federal_eitc * p.match
        applicable_refundable_eitc = max_(total_refundable_eitc_amount - md_tax, 0)

        return (
            does_not_qualify_for_unmarried_childless_eitc * applicable_refundable_eitc
        )
