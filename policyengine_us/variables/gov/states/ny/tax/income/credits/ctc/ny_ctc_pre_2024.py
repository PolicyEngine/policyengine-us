from policyengine_us.model_api import *
from policyengine_core.tracers import TracingParameterNode
from policyengine_us.tools.period_branch import drop_recomputed_values
from policyengine_us.tools.pinned_tbs import (
    CREDIT_DEPENDENT_VARIABLES,
    get_pre_tcja_ctc_tbs,
)
from policyengine_us.variables.gov.states.ny.tax.income.adjusted_gross_income.ny_recomputed_federal_agi import (
    get_ny_recomputed_branch,
)


class ny_ctc_pre_2024(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY CTC pre-2024 rules"
    documentation = (
        "New York's Empire State Child Credit under pre-2024 rules (original system)"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606",  # (c-1)
        # 2020 IT-213 instructions: the credit uses recomputed federal AGI.
        "https://www.tax.ny.gov/pdf/2020/inc/it213i_2020.pdf#page=2",
        # 2022 IT-213, lines 9-12: prorate the federal credit to the
        # children aged at least four.
        "https://www.tax.ny.gov/pdf/2022/inc/it213_2022_fill_in.pdf#page=2",
    )
    defined_for = "ny_ctc_pre_2024_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.credits.ctc
        person = tax_unit.members
        age = person("age", period)
        agi = tax_unit("ny_recomputed_federal_agi", period)

        # Original CTC rules (pre-2025 and post-2027)
        if not p.pre_tcja:
            federal_ctc = tax_unit("ctc", period)
            gov = parameters(period).gov
            qualifies_for_federal_ctc = person("ctc_qualifying_child", period)
        else:
            # Initialize pre-TCJA CTC branch with cached pinned parameters
            # (see tools/pinned_tbs.py, issue #8114).
            # IT-213 Worksheet A computes the federal credit with recomputed
            # federal AGI (IT-201 line 19a), so the branch starts from the
            # one where federal AGI is line 19a when they differ.
            recomputed = get_ny_recomputed_branch(
                tax_unit, period, keep_reported_tax_and_eitc=True
            )
            simulation = tax_unit.simulation if recomputed is None else recomputed
            pre_tcja_ctc = get_branch_for_period(simulation, "pre_tcja_ctc", period)
            pre_tcja_ctc.tax_benefit_system = get_pre_tcja_ctc_tbs(
                simulation.tax_benefit_system
            )
            branch_parameters = pre_tcja_ctc.tax_benefit_system.parameters
            if tax_unit.simulation.trace:
                # This formula reads the pinned tree itself, not through its
                # ``parameters`` argument. Record those reads as core records
                # the argument's: in this simulation's tracer, under its
                # branch name.
                branch_parameters = TracingParameterNode(
                    branch_parameters,
                    tax_unit.simulation.tracer,
                    tax_unit.simulation.branch_name,
                )
            # Recalculate every CTC formula variable under the pinned rules, a
            # supplied current-law value included.
            drop_recomputed_values(pre_tcja_ctc, ["ctc", *CREDIT_DEPENDENT_VARIABLES])
            # Calculate pre-TCJA CTC. IT-213 Worksheet A, line 1 counts every
            # child on form line 4, including children under the NY minimum
            # age; lines 9-12 below prorate the result.
            max_federal_ctc = pre_tcja_ctc.tax_unit("ctc", period)

            # Limit by actual tax liability (for non-refundable portion)
            limiting_tax = pre_tcja_ctc.tax_unit("ctc_limiting_tax_liability", period)
            non_refundable_ctc = min_(max_federal_ctc, limiting_tax)

            # Get refundable portion (requires earned income)
            refundable_ctc = pre_tcja_ctc.tax_unit("refundable_ctc", period)

            # Total federal CTC they can actually claim
            federal_ctc = non_refundable_ctc + refundable_ctc

            qualifies_for_federal_ctc = pre_tcja_ctc.person(
                "ctc_qualifying_child", period
            )
            gov = branch_parameters(period).gov

        # Remaining logic is based on NY parameters.
        qualifies = qualifies_for_federal_ctc & (age >= p.minimum_age)
        qualifying_children = tax_unit.sum(qualifies)
        # IT-213 lines 9-12: divide the federal credit by the number of
        # children who qualify for it (line 4) and multiply by the number of
        # those children who meet the NY minimum age (line 5).
        federal_children = tax_unit.sum(qualifies_for_federal_ctc)
        share = np.divide(
            qualifying_children,
            federal_children,
            out=np.zeros_like(federal_ctc),
            where=federal_children > 0,
        )
        federal_match = federal_ctc * share * p.amount.percent
        # Filers receive a minimum amount per child unless their federal AGI
        # exceeds the CTC phase-out threshold (IT-213, line 3: "$110,000 or
        # less" for joint filers).
        minimum = p.amount.minimum * qualifying_children
        federal_threshold = gov.irs.credits.ctc.phase_out.threshold[
            tax_unit("filing_status", period)
        ]
        eligible_for_minimum = agi <= federal_threshold
        applicable_minimum = eligible_for_minimum * minimum
        return max_(applicable_minimum, federal_match)
