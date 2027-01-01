from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_ald_person import (
    form_7206_line_14,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.id.tax.income.subtractions.id_health_insurance_premiums_itemized_overlap import (
    health_premiums_line_8,
)


class id_long_term_care_premiums_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho long-term care insurance premiums subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022Q/",
        # PDF pages 49-50 (Form 39R, line 19 and worksheet lines 11-15).
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=49",
    )

    def formula(tax_unit, period, parameters):
        available, overlap = long_term_care_amounts(tax_unit, period, parameters)
        # Line 13 is zero for filers taking the Idaho standard deduction.
        itemizes = tax_unit("id_itemizes", period)
        return available - where(itemizes, overlap, 0)


def long_term_care_amounts(tax_unit, period, parameters):
    """Form 39R line 11 less line 14, and the part lost if itemizing."""
    person = tax_unit.members
    # Line 11 includes the full premium, even above the federal age limit.
    premiums = person("long_term_health_insurance_premiums", period)
    if (premiums > 0).any():
        filer = not_(person("is_tax_unit_dependent", period))
        own_deduction = max_(
            0, person("self_employed_health_insurance_ald_person", period)
        )
        own_care = person(
            "self_employed_health_insurance_ald_long_term_care_part", period
        )
        # Section 63-3022Q covers premiums the taxpayer paid. A dependent who
        # deducts the premium as self-employed is its payer.
        # Another household's entry can turn a blank deduction into zero.
        # Check whether Form 7206 also covers more than medical premiums.
        medical_premiums = person("self_employed_health_insurance_premiums", period)
        form_care = form_7206_line_14(person, period) - medical_premiums
        # Another return can leave a zero in place of a calculated amount.
        # Preserve explicit zeros and restore only missing entries.
        limits = parameters(period).gov.irs.deductions.itemized.medical
        limit = limits.long_term_care_premium_limit.calc(
            person("age", period), right=True
        )
        care_name = "eligible_long_term_care_premiums"
        stored = person(care_name, period)
        own_eligible = where(
            reported(person, care_name, period), stored, min_(premiums, limit)
        )
        income_name = "total_self_employment_income"
        profit = add(
            person, period, ["self_employment_income", "sstb_self_employment_income"]
        )
        missing_profit = (
            (profit > 0)
            & (person(income_name, period) == 0)
            & ~reported(person, income_name, period)
        )
        # When only the premium is missing, Form 7206 line 13 still gives
        # the earned income available after business deductions.
        earned = person("self_employed_health_insurance_earned_income_limit", period)
        own_business = (
            person("is_self_employed", period)
            & (own_eligible > 0)
            & (missing_profit | (stored == 0))
            & (where(missing_profit, profit, earned) > medical_premiums)
        )
        counted = filer | ~((own_care > 0) | (form_care > 0) | own_business)
        paid = tax_unit.sum(premiums * counted)

        # Line 14. Allocate the filers' deduction to medical premiums first,
        # as in id_qualified_health_insurance_premiums.
        medical_parts = tax_unit.sum((own_deduction - own_care) * filer)
        deduction = max_(0, tax_unit("self_employed_health_insurance_ald", period))
        filer_care = min_(
            tax_unit.sum(own_care * filer), max_(0, deduction - medical_parts)
        )
        eligible = tax_unit.sum(own_eligible * counted)
        # An entered deduction can also take the spouse's or a dependent's
        # premiums after both filers' medical premiums.
        pooled_medical = tax_unit("itemized_medical_expenses_excluded_premiums", period)
        pooled_care = min_(eligible, max_(0, deduction - pooled_medical))
        deducted_elsewhere = max_(filer_care, pooled_care)

        # Line 2 excludes premiums already deducted on line 14.
        schedule_a_care = max_(0, eligible - deducted_elsewhere)
        # An entered split cannot include more than remains after line 14.
        # Keep the estimate for returns with no split, even in a mixed batch.
        care_component = "itemized_medical_expenses_long_term_care_premiums"
        supplied = reported(tax_unit, "itemized_medical_expenses", period) & reported(
            tax_unit, care_component, period
        )
        if supplied.any():
            schedule_a_care = where(
                supplied,
                min_(schedule_a_care, max_(0, tax_unit(care_component, period))),
                schedule_a_care,
            )
        # Line 12 is line 6 less line 1 (Schedule A health premiums), floored at zero.
        medical = tax_unit("id_health_insurance_premiums_medical_deduction", period)
        health = health_premiums_line_8(tax_unit, period)
        # A subtotal without its exclusion doesn't show whether Schedule A held
        # premiums deducted on Schedule 1; keep them off line 1.
        qualifying = "id_qualified_health_insurance_premiums"
        missing_exclusion = (
            reported(tax_unit, "itemized_medical_expenses", period)
            & ~reported(tax_unit, "itemized_medical_expenses_applied_exclusion", period)
            & ~reported(tax_unit, qualifying, period)
        )
        health = where(
            missing_exclusion, min_(health, tax_unit(qualifying, period)), health
        )
        available = max_(0, paid - deducted_elsewhere)
        overlap = min_(schedule_a_care, max_(0, medical - health))
        return available, min_(available, overlap)
    return 0, 0
