from policyengine_us.model_api import *
from policyengine_us.tools.childcare_inputs import (
    CHILDCARE_TOTALS,
    childcare_input_mask,
)
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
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
        "https://www.irs.gov/pub/irs-prior/i2441--2025.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        childcare = tax_unit("tax_unit_childcare_expenses", period)
        person = tax_unit.members
        qualifying_person = person("is_cdcc_eligible", period)
        # Survey data report what families paid after subsidies. The equal
        # shares inferred from that amount are not individual provider bills.
        if not holds_dataset_inputs(tax_unit.simulation):
            childcare = qualifying_expenses_by_person(
                tax_unit, period, parameters, childcare, qualifying_person
            )

        # Under IRC 152(b)(1), a filer who can be claimed as a dependent
        # generally has no qualifying child unless the child cannot self-care.
        qualifying_child = qualifying_person & person("is_child", period)
        dependent_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        return where(dependent_filer & ~tax_unit.any(qualifying_child), 0, childcare)


def qualifying_expenses_by_person(
    tax_unit, period, parameters, childcare, qualifying_person
):
    person = tax_unit.members
    colorado = tax_unit.household("state_code", period) == StateCode.CO
    itemized = childcare_input_mask(person, "pre_subsidy_childcare_expenses", period)
    if not np.any(itemized) and not np.any(colorado):
        return childcare

    spm = tax_unit.spm_unit
    spm_unit = spm.reference_entity
    if isinstance(itemized, np.ndarray):
        itemized = spm.any(itemized)
    supplied = {}
    for name in CHILDCARE_TOTALS:
        population = tax_unit if name == "tax_unit_childcare_expenses" else spm_unit
        mask = childcare_input_mask(population, name, period)
        supplied[name] = (
            spm.transform_and_bubble_up(mask)
            if population is spm_unit and isinstance(mask, np.ndarray)
            else mask
        )

    # Direct net expense inputs take precedence. A subsidy input replaces
    # only that family's payment, including when the reported amount is zero.
    reported_net = (
        supplied["tax_unit_childcare_expenses"] | supplied["childcare_expenses"]
    )
    if np.all(reported_net):
        return childcare
    subsidy = spm("child_care_subsidies", period)
    use_ccap = tax_unit.filled_array(False)
    if np.any(colorado):
        ccap = spm("co_ccap_subsidy", period, options=[ADD])
        colorado_total = where(
            supplied["co_child_care_subsidies"],
            spm("co_child_care_subsidies", period),
            ccap,
        )
        subsidy = where(
            colorado & np.logical_not(supplied["child_care_subsidies"]),
            colorado_total,
            subsidy,
        )
        # A matching annual total preserves the monthly payment schedule.
        use_ccap = colorado & (ccap > 0) & np.isclose(subsidy, ccap, rtol=1e-7, atol=0)

    # When only an annual payment is known, use the same child shares as
    # tax_unit_childcare_expenses. Rebuild the net from this family's inputs
    # because a different family's total can displace the aggregate formula.
    gross = person("pre_subsidy_childcare_expenses", period)
    bill = where(
        itemized, spm.sum(gross), spm("spm_unit_pre_subsidy_childcare_expenses", period)
    )
    child = person("is_child", period)
    share = tax_unit.sum(child) / max_(spm.sum(child), 1)
    net = max_(bill - subsidy, 0) * share
    unallocated = (subsidy > 0) & ~use_ccap
    childcare = where(
        colorado & unallocated & np.logical_not(reported_net), net, childcare
    )

    by_person = (itemized | use_ccap) & np.logical_not(reported_net)
    if not np.any(by_person):
        return childcare

    ages = cdcc_monthly_ages(person, period, person("age", period))
    if ages is None and not np.any(use_ccap):
        qualified = tax_unit.sum(gross * qualifying_person)
    else:
        annual_override = childcare_input_mask(person, "is_cdcc_eligible", period)
        qualified = tax_unit.filled_array(0.0)
        for index, month in enumerate(period.get_subperiods(MONTH)):
            eligible = qualifying_person
            if ages is not None:
                eligible = where(
                    annual_override,
                    qualifying_person,
                    cdcc_eligible_at_age(person, period, parameters, ages[index]),
                )
            expenses = tax_unit.sum(gross * eligible) / MONTHS_IN_YEAR
            if np.any(use_ccap):
                colorado_expenses = colorado_cdcc_expenses(
                    tax_unit, month, eligible, bill / MONTHS_IN_YEAR, share
                )
                expenses = where(use_ccap, colorado_expenses, expenses)
            qualified += expenses

    qualified = where(unallocated, min_(qualified, net), qualified)
    return where(by_person, qualified, childcare)


def colorado_cdcc_expenses(tax_unit, month, eligible, bill, share):
    unpaid = tax_unit.members("co_ccap_unreimbursed_childcare_expenses", month)
    qualified = tax_unit.sum(unpaid * eligible)
    spm = tax_unit.spm_unit
    excess = co_ccap_subsidy_exceeds_covered_charges(spm.reference_entity, month)
    if not np.any(excess):
        return qualified

    # An unmatched payment can reduce the remaining bill for this month,
    # but cannot turn another person's care into a qualified expense.
    remaining = max_(bill - spm("co_ccap_subsidy", month), 0) * share
    return where(
        spm.transform_and_bubble_up(excess), min_(qualified, remaining), qualified
    )
