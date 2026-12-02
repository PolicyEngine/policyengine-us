from policyengine_us.model_api import *


def _separate_filer_basis(tax_unit, period, separate, agi, children):
    if not separate.any():
        return agi, children

    # With both separate returns in the model, use the marital unit to
    # pool the spouses' AGIs and qualifying children once per return.
    person = tax_unit.members
    marital_unit = person.marital_unit
    separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
    paired_head = (
        separate_head
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(separate_head) == 2)
    )
    paired = tax_unit.any(paired_head)
    joint_agi = tax_unit.sum(
        where(paired_head, marital_unit.sum(tax_unit.project(agi)), 0)
    )
    joint_children = tax_unit.sum(
        where(paired_head, marital_unit.sum(tax_unit.project(children)), 0)
    )
    # A household with just one separate return can supply the spouse's AGI.
    if has_input_for_period(
        tax_unit.simulation, "spouse_separate_adjusted_gross_income", period
    ):
        spouse_agi = tax_unit("spouse_separate_adjusted_gross_income", period)
        agi = agi.astype(np.float64) + where(separate, spouse_agi, 0)

    return (
        where(paired, joint_agi, agi),
        where(paired, joint_children, children),
    )


class nm_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico child income tax credit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503818/BQCwhgziBcwMYgK4DsDWszIQewE4BUBTADwBdoAvbRABwEtsBaAfX2zgEYAWABgFYeAZgAcHYQEoANMmylCEAIqJCuAJ7QA5BskRCYXAiUr1WnXoMgAynlIAhdQCUAogBknANQCCAOQDCTyVIwACNoUnZxcSA",
        "https://realfile.tax.newmexico.gov/2025pit-rc-ins.pdf#page=10",
    )
    defined_for = StateCode.NM
    end = "2031-12-31"  # NMSA 7-2-18.34(A)

    # Laws 2022, Chapter 47, Section 5(A): tax years beginning January 1, 2023.
    # https://www.nmlegis.gov/Sessions/22%20Regular/final/HB0163.pdf#page=14
    # Laws 2023, Chapter 211, Section 43(A) retains Section 9's 2023 onset.
    # https://www.nmlegis.gov/Sessions/23%20Regular/final/HB0547.pdf#page=118
    def formula_2023_01_01(tax_unit, period, parameters):
        # NMSA 7-2-2(A) uses federal AGI. PIT-RC points to PIT-1, line 9.
        agi = tax_unit("adjusted_gross_income", period)
        # NMSA 7-2-18.34(J)(2) defines qualifying children by IRC 152(c),
        # without the Social Security number requirement of the federal EITC.
        children = tax_unit("nm_ctc_qualifying_children", period)
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        # NMSA 7-2-18.34(A) allows the credit to "a taxpayer who is a resident
        # and is not a dependent of another individual". On a joint return a
        # spouse who is not a dependent may still claim it (PIT-RC: "your
        # spouse may still qualify to claim rebates or credits").
        every_filer_dependent = tax_unit("every_filer_is_dependent_elsewhere", period)
        # NMSA 7-2-18.34(G) awards half of the hypothetical joint credit.
        agi, children = _separate_filer_basis(tax_unit, period, separate, agi, children)
        p = parameters(period).gov.states.nm.tax.income.credits.ctc
        amount = p.amount.calc(agi, right=True) * children
        denominator = where(separate, 2, 1)
        return where(every_filer_dependent, 0, amount / denominator)
