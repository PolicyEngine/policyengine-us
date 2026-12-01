from policyengine_us.model_api import *
from policyengine_us.tools.childcare_inputs import (
    CHILDCARE_TOTALS,
    childcare_input_mask,
)
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_eligible import (
    cdcc_eligible_at_age,
    cdcc_monthly_ages,
)
from policyengine_us.variables.gov.states.co.ccap.co_ccap_unreimbursed_childcare_expenses import (
    co_ccap_subsidy_exceeds_covered_charges,
)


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
        if np.any(colorado):
            childcare = colorado_cdcc_expenses(
                tax_unit, period, parameters, childcare, qualifying_person, colorado
            )

        # Under IRC 152(b)(1), a filer who can be claimed as a dependent
        # generally has no qualifying child unless the child cannot self-care.
        qualifying_child = qualifying_person & person("is_child", period)
        dependent_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        return where(dependent_filer & ~tax_unit.any(qualifying_child), 0, childcare)


def colorado_cdcc_expenses(
    tax_unit, period, parameters, childcare, qualifying_person, colorado
):
    spm = tax_unit.spm_unit
    spm_unit = spm.reference_entity
    supplied = {}
    has_total = False
    for name in CHILDCARE_TOTALS:
        population = tax_unit if name == "tax_unit_childcare_expenses" else spm_unit
        mask = childcare_input_mask(population, name, period)
        supplied[name] = (
            spm.transform_and_bubble_up(mask)
            if population is spm_unit and isinstance(mask, np.ndarray)
            else mask
        )

        # A total supplied for this unit takes precedence over attribution.
        has_total = has_total | supplied[name]

    subsidy = spm("co_child_care_subsidies", period)
    if has_input_for_period(tax_unit.simulation, "co_child_care_subsidies", period):
        subsidy = where(
            supplied["co_child_care_subsidies"],
            subsidy,
            spm("co_ccap_subsidy", period, options=[ADD]),
        )
    reimbursed = colorado & (subsidy > 0) & np.logical_not(has_total)
    if not np.any(reimbursed):
        return childcare

    months = period.get_subperiods(MONTH)
    unattributed = np.logical_or.reduce(
        [co_ccap_subsidy_exceeds_covered_charges(spm_unit, month) for month in months]
    )
    attributable = reimbursed & ~spm.transform_and_bubble_up(unattributed)
    if np.any(attributable):
        person = tax_unit.members
        monthly_ages = cdcc_monthly_ages(person, period, person("age", period))
        if monthly_ages is None:
            net = person(
                "co_ccap_unreimbursed_childcare_expenses", period, options=[ADD]
            )
            qualified = tax_unit.sum(net * qualifying_person)
        else:
            annual_override = childcare_input_mask(person, "is_cdcc_eligible", period)
            qualified = tax_unit.filled_array(0.0)
            for month, age in zip(months, monthly_ages):
                eligible = where(
                    annual_override,
                    qualifying_person,
                    cdcc_eligible_at_age(person, period, parameters, age),
                )
                net = person("co_ccap_unreimbursed_childcare_expenses", month)
                qualified += tax_unit.sum(net * eligible)
        childcare = where(attributable, qualified, childcare)

    # If a payment cannot be matched to charges, the annual net amount
    # still reflects that reimbursement. Reconstruct the net only where
    # an unrelated unit's input displaced the ordinary aggregate formula.
    if any(
        has_input_for_period(tax_unit.simulation, name, period)
        for name in CHILDCARE_TOTALS
    ):
        fallback = reimbursed & ~attributable
        if np.any(fallback):
            gross = add(spm, period, ["pre_subsidy_childcare_expenses"])
            children = add(tax_unit, period, ["is_child"])
            spm_children = add(spm, period, ["is_child"])
            net = max_(gross - subsidy, 0) * children / max_(spm_children, 1)
            childcare = where(fallback, net, childcare)
    return childcare
