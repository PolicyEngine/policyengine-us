from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable

SHARE = "de_itemized_deductions_allowed_share"
TAXES = (
    "de_income_tax_if_claiming_refundable_eitc",
    "de_income_tax_if_claiming_non_refundable_eitc",
)
# One way from both taxes to the share, on which each result reads the next one.
# The taxes can do without the share only if something replaces one of these.
WAY_TO_SHARE = (
    "de_income_tax",
    "de_income_tax_before_refundable_credits",
    "de_income_tax_before_refundable_credits_joint",
    "de_income_tax_before_non_refundable_credits_unit",
    "de_income_tax_before_non_refundable_credits_joint",
    "de_taxable_income_joint",
    "de_deduction_joint",
    "de_itemized_deductions_joint",
    "de_itemized_deductions_unit",
    SHARE,
)


def both_taxes_need_the_share(tax_unit, period, parameters):
    """Whether the comparison works out the allowed share of itemized deductions.

    A tax doesn't need it if somebody enters a result between the two. A reform
    can make the share depend on the choice between the credits, or can supply
    one of these results for all years. A read-only
    itemizing branch can't work out the share itself, only its own branches can.
    """
    simulation = tax_unit.simulation
    if simulation.branch_name == "itemizing" and getattr(
        simulation, "read_only", False
    ):
        return False
    system = simulation.tax_benefit_system
    if any(
        reform_changed_variable(system, name, period)
        for name in (
            "itemized_taxable_income_deductions_allowed_share",
            *TAXES,
            *WAY_TO_SHARE,
        )
    ):
        return False
    if any(
        has_input_for_period(simulation, name, period)
        for name in (*TAXES, *WAY_TO_SHARE)
    ):
        return False
    # The federal limitation has no values before 2009.
    limitation = parameters(period).gov.irs.deductions.itemized.limitation
    return (
        hasattr(limitation, "applies")
        and limitation.applies
        and limitation.obbb.applies
    )


class de_claims_refundable_eitc(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Filer claims refundable Delaware EITC"
    unit = USD
    documentation = "Whether the filer claims the refundable over the non-refundable Delaware Earned Income Tax Credit."
    definition_period = YEAR
    defined_for = StateCode.DE

    def formula(tax_unit, period, parameters):
        # Each of the two calculations below runs in a branch of its own. The share of
        # the itemized deductions that is allowed is the same in both, so work it out
        # before they branch, and they inherit it. In them it would open one more
        # branch, which starts without any result and repeats the cash aid and the
        # housing assistance of every state.
        if both_taxes_need_the_share(tax_unit, period, parameters):
            tax_unit(SHARE, period)
        de_income_tax_if_claiming_refundable_eitc = tax_unit(
            "de_income_tax_if_claiming_refundable_eitc", period
        )
        de_income_tax_if_claiming_non_refundable_eitc = tax_unit(
            "de_income_tax_if_claiming_non_refundable_eitc", period
        )
        return (
            de_income_tax_if_claiming_refundable_eitc
            < de_income_tax_if_claiming_non_refundable_eitc
        )
