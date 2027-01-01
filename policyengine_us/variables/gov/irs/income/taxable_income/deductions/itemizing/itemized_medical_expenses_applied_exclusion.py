from policyengine_us.model_api import *


class itemized_medical_expenses_applied_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Self-employed premium exclusion applied to Schedule A medical expenses"
    unit = USD
    definition_period = YEAR
    reference = [
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec162.htm",
        "https://www.irs.gov/instructions/i1040sca",
    ]
    documentation = (
        "Filer medical and eligible long-term care premiums excluded by the "
        "federal subtotal. Supply the total of both with a caller-supplied "
        "subtotal that already leaves out premiums deducted through the "
        "self-employed health insurance deduction. Allocate it to the filers' "
        "medical premiums first for federal purposes. From 2025, Idaho uses "
        "the filers' Form 7206 breakdown to keep the long-term care share "
        "off health premiums. States retaining gross paid costs restore "
        "the exclusion. A legacy supplied subtotal can include dependents' "
        "medical premiums. Its accompanying exclusion can include their "
        "deducted amounts, which Montana and New Jersey identify as the "
        "amount above the filers' own computed exclusion, capped by the "
        "dependents' computed medical exclusion. Core clears input provenance "
        "on deletion, so recalculating a deleted subtotal also restores its "
        "applied exclusion."
    )

    def formula(tax_unit, period, parameters):
        if has_input_for_period(
            tax_unit.simulation, "itemized_medical_expenses", period
        ):
            return 0
        # Medical insurance premiums and eligible long-term care premiums the
        # self-employed health insurance deduction took.
        return add(
            tax_unit,
            period,
            [
                "itemized_medical_expenses_excluded_premiums",
                "itemized_medical_expenses_excluded_long_term_care_premiums",
            ],
        )
