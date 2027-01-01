from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    additional_tax_credit_is_entered,
    own_choice,
    personal_credits_by_table,
)
from policyengine_us.variables.gov.states.ar.tax.income.ar_uses_low_income_tax_tables import (
    low_income_table_sets_joint_tax,
)


class ar_files_separately(Variable):
    value_type = bool
    entity = TaxUnit
    label = "married couple files separately on the Arkansas tax return"
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2023_AR1000F_FullYearResidentIndividualIncomeTaxReturn.pdf",
        # Filing Status 4: "IF ONE SPOUSE HAD A TOTAL NEGATIVE INCOME, YOU
        # MUST FILE MARRIED FILING JOINTLY."
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        return separate_returns_cost_less(tax_unit, period, parameters)


def separate_returns_cost_less(tax_unit, period, parameters):
    itax_indiv = add(
        tax_unit,
        period,
        ["ar_income_tax_before_non_refundable_credits_indiv"],
    )
    itax_joint = add(
        tax_unit,
        period,
        ["ar_income_tax_before_non_refundable_credits_joint"],
    )
    # The additional tax credit for qualified individuals uses
    # different income bases for joint vs separate filing,
    # which can change which path is cheaper. Other credits
    # (personal, CDCC) are the same for both paths, except the
    # 65 Special credit below. We compute
    # the credit for each path independently to avoid a circular
    # dependency (ar_files_separately -> credit -> ar_files_separately).
    # KEEP IN SYNC with
    # ar_additional_tax_credit_for_qualified_individuals_person.py
    p = parameters(
        period
    ).gov.states.ar.tax.income.credits.additional_tax_credit_for_qualified_individuals
    person = tax_unit.members
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    # Joint path credit: uses net taxable income (AGI when low
    # income table applies) with joint multiplier.
    net_income = person("ar_net_taxable_income_joint", period)
    joint_income = tax_unit.sum(net_income)
    multiplier = where(joint, p.joint_multiplier, 1)
    max_joint = p.max_amount * multiplier
    increment = max_(p.reduction.increment, 1)
    excess_joint = max_(joint_income - p.reduction.start, 0)
    increments_joint = np.ceil(excess_joint / increment)
    reduction_joint = increments_joint * p.reduction.amount * multiplier
    credit_joint = max_(max_joint - reduction_joint, 0)
    # Separate path credit: uses individual taxable income.
    indiv_income = person("ar_taxable_income_indiv", period)
    excess_sep = max_(indiv_income - p.reduction.start, 0)
    increments_sep = np.ceil(excess_sep / increment)
    reduction_sep = increments_sep * p.reduction.amount
    sep_credit_person = max_(p.max_amount - reduction_sep, 0)
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    credit_sep = tax_unit.sum(sep_credit_person * head_or_spouse)
    # Only a married couple can file separately on the same Arkansas
    # return; single, head-of-household, and surviving-spouse filers
    # always take the combined (joint) path. Without this gate an
    # unmarried filer could be routed to the separate path and pick up
    # the separate-path additional tax credit for qualified individuals,
    # which reads regular individual taxable income rather than the
    # low-income-table net taxable income.
    statuses = filing_status.possible_values
    married = (filing_status == statuses.JOINT) | (filing_status == statuses.SEPARATE)
    # A couple must file jointly if either spouse had a total negative
    # income. Total income (line 23) is each spouse's column of gross
    # income less the exemptions subtracted within it, before any floor.
    total_income = person("ar_gross_income_indiv", period) - person(
        "ar_exemptions", period
    )
    negative_total_income = tax_unit.any(head_or_spouse & (total_income < 0))
    if additional_tax_credit_is_entered(tax_unit, period):
        credit_joint = credit_sep = 0
    # Only a joint return in the low income table has the 65 Special credit of
    # filers who leave the retirement income exemption out.
    special = personal_credits_by_table(tax_unit, period, parameters)[1]
    uses_low = low_income_table_sets_joint_tax(tax_unit, period, parameters)
    # Compare after filing-method-sensitive credits.
    separate_cheaper = (itax_indiv - credit_sep) < (
        itax_joint - credit_joint - special * uses_low
    )
    return married & ~negative_total_income & separate_cheaper


def files_separately(tax_unit, period, parameters):
    """How each couple files, whatever another tax unit entered."""
    return own_choice(
        tax_unit,
        period,
        parameters,
        "ar_files_separately",
        separate_returns_cost_less,
    )
