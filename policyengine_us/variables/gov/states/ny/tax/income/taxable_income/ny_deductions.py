from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    coordinated_spouse_heads,
)


class ny_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY income deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/613",
        "https://www.nysenate.gov/legislation/laws/TAX/615",
        "https://www.tax.ny.gov/pdf/2017/inc/it201i_2017.pdf#page=20",
        "https://www.tax.ny.gov/legal/2020/pit-corp-changes.htm",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        standard = tax_unit("ny_standard_deduction", period)
        itemizes = tax_unit("ny_itemized_election_applies", period)
        if not itemizes.any():
            return standard

        itemized = tax_unit("ny_itemized_deductions", period)
        p = parameters(period).gov.states.ny.tax.income.deductions.standard
        if p.minimum_when_itemizing:
            # Section 613 (amended April 3, 2020) recomputes liability with the
            # larger allowable standard deduction. For married separate filers
            # both required to file (section 615(b)(1)), a standard deduction is
            # not allowable on one return while the other spouse has itemized >=
            # standard; when both spouses are below standard, giving both the
            # standard deduction preserves matching elections under § 615(b)(1).
            below_standard = itemizes & (itemized < standard)
            if below_standard.any():
                spouse_heads = coordinated_spouse_heads(tax_unit, period, itemizes)
                marital_unit = tax_unit.members.marital_unit
                above_or_eq_std_head = spouse_heads & tax_unit.project(
                    itemized >= standard
                )
                partner_needs_itemized = tax_unit.any(
                    spouse_heads & (marital_unit.sum(above_or_eq_std_head) >= 1)
                )
                deduction = where(
                    partner_needs_itemized, itemized, max_(itemized, standard)
                )
            else:
                deduction = max_(itemized, standard)
        else:
            deduction = itemized
        return where(itemizes, deduction, standard)
