from policyengine_us.model_api import *


class charitable_deduction_for_non_itemizers(Variable):
    value_type = float
    entity = TaxUnit
    label = "Charitable deduction for non-itemizers"
    unit = USD
    documentation = (
        "Charitable deduction for non-itemizers under 26 U.S.C. 170(p), taken "
        "from adjusted gross income (2021 Form 1040 line 12b, and from 2026). "
        "The 2020 deduction for non-itemizers is above the line: "
        "charitable_contributions_ald."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2021.pdf#page=32",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=165",
    )

    def formula(tax_unit, period, parameters):
        return non_itemizer_charitable_deduction(
            tax_unit, period, parameters, "positive_agi"
        )


def non_itemizer_charitable_deduction(
    tax_unit,
    period,
    parameters,
    agi_variable,
    *,
    cash_variable="federal_scholarship_charitable_cash_donations",
):
    p = parameters(period).gov.irs.deductions.itemized.charity
    filing_status = tax_unit("filing_status", period)
    dollar_cap = p.non_itemizers_amount[filing_status]
    if not dollar_cap.any():
        return dollar_cap

    person = tax_unit.members
    eligible = charitable_deduction_eligible_members(tax_unit, period)

    # Section 170(p) covers current-year cash gifts to section 170(b)(1)(A)
    # organizations. The inputs cannot distinguish supporting organizations
    # or donor-advised funds, which the statute excludes.
    cash = person(cash_variable, period)
    eligible_cash = tax_unit.sum(where(eligible, cash, 0))
    # Candidate: us:2021-non-itemizer-charity-cash-ceiling
    # Candidate: us:non-itemizer-charity-cash-ceiling
    # The 2021 rate assumes the temporary election for qualified cash.
    # Section 170(p) excludes the itemized floor and carryovers.
    contribution_base = max_(0, tax_unit(agi_variable, period))
    return min_(min_(dollar_cap, eligible_cash), p.ceiling.all * contribution_base)


def charitable_deduction_eligible_members(
    tax_unit, period, require_eligible_head=False
):
    """Identify the taxpayers whose gifts belong on the return.

    With require_eligible_head, a unit whose only head is a dependent also
    falls back to its oldest member who is not a dependent.
    """
    filing_status = tax_unit("filing_status", period)
    person = tax_unit.members
    head = person("is_tax_unit_head", period)
    joint = filing_status == filing_status.possible_values.JOINT
    joint_spouse = tax_unit.project(joint) & person("is_tax_unit_spouse", period)
    dependent = person("is_tax_unit_dependent", period)
    one_person = tax_unit.nb_persons() == 1
    eligible = ((head | joint_spouse) & ~dependent) | tax_unit.project(one_person)
    if require_eligible_head:
        missing_head = ~tax_unit.any(head & ~dependent) & ~one_person
    else:
        missing_head = ~tax_unit.any(head) & ~one_person
    if missing_head.any():
        # Adult-based role inference can leave a minor filer without a head.
        # Rank the oldest available member, excluding any supplied dependents.
        candidates = tax_unit.project(missing_head) & ~joint_spouse
        simulation = person.simulation
        holder = simulation.get_holder("is_tax_unit_dependent")
        if not holder.is_derived(period, simulation.branch_name):
            candidates &= ~dependent
        eligible |= person.get_rank(tax_unit, -person("age", period), candidates) == 0
    return eligible
