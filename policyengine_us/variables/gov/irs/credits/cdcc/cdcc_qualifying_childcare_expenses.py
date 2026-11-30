from policyengine_us.model_api import *


class cdcc_qualifying_childcare_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Childcare expenses that count for the child and dependent care credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/21#b_2_A",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
        # IRS Instructions for Form 2441, PDF pages 1-2
        "https://www.irs.gov/pub/irs-pdf/i2441.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        childcare = tax_unit("tax_unit_childcare_expenses", period)
        person = tax_unit.members
        qualifying_person = person("is_cdcc_eligible", period)
        colorado = tax_unit.household("state_code", period) == StateCode.CO
        # Preserve net expenses or subsidies supplied as totals. For modeled
        # Colorado payments, use each qualifying person's unreimbursed bill.
        aggregate_inputs = (
            "tax_unit_childcare_expenses",
            "childcare_expenses",
            "child_care_subsidies",
            "co_child_care_subsidies",
        )
        if np.any(colorado) and not any(
            has_input_for_period(tax_unit.simulation, name, period)
            for name in aggregate_inputs
        ):
            reimbursed = colorado & (
                tax_unit.spm_unit("co_child_care_subsidies", period) > 0
            )
            if np.any(reimbursed):
                net = person(
                    "co_ccap_unreimbursed_childcare_expenses", period, options=[ADD]
                )
                childcare = where(
                    reimbursed, tax_unit.sum(net * qualifying_person), childcare
                )

        # Under IRC 152(b)(1), a filer who can be claimed as a dependent
        # generally has no qualifying child unless the child cannot self-care.
        qualifying_child = qualifying_person & person("is_child", period)
        dependent_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        return where(dependent_filer & ~tax_unit.any(qualifying_child), 0, childcare)
