from policyengine_us.model_api import *


class capped_qualified_tuition_expenses_ald(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified tuition expenses above-the-line deduction (capped)"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Tuition and fees above-the-line deduction from IRS Form 8917 "
        "(pre-2021 only). Applies the IRC 222(b)(2) cap using a locally "
        "computed MAGI to avoid a circular dependency on "
        "`adjusted_gross_income`."
    )
    reference = (
        "https://www.irs.gov/pub/irs-prior/f8917--2020.pdf#page=1",
        # 2020 Pub. 970, Worksheet 6-1, MAGI for the Tuition and Fees Deduction.
        "https://www.irs.gov/pub/irs-prior/p970--2020.pdf#page=46",
        # Law was repealed starting tax year 2021.
        "https://irc.bloombergtax.com/public/uscode/doc/irc/section_222",
    )

    def formula(tax_unit, period, parameters):
        # This variable contributes to the ALD list only in years when
        # `capped_qualified_tuition_expenses_ald` is listed in
        # `gov.irs.ald.deductions`. If a reform removes it, return 0.
        all_alds = parameters(period).gov.irs.ald.deductions
        if "capped_qualified_tuition_expenses_ald" not in all_alds:
            return 0
        # Married filing separately cannot take the tuition deduction.
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        qualified_tuition_expenses = add(
            tax_unit, period, ["qualified_tuition_expenses"]
        )
        if not np.any(qualified_tuition_expenses):
            return 0
        # Use taxable section 86 benefits from Form 1040 line 6b. Publication
        # 915 Worksheet 1 computes them before the tuition deduction. Total
        # UI stands in for taxable UI; keep the gross-income source gating.
        irs = parameters(period).gov.irs
        gross_income_sources = irs.gross_income.sources
        person = tax_unit.members
        not_dependent = ~person("is_tax_unit_dependent", period)
        safe_sources = [
            (
                "total_unemployment_compensation"
                if src == "taxable_unemployment_compensation"
                else src
            )
            for src in gross_income_sources
        ]
        magi = 0
        for source in safe_sources:
            magi += not_dependent * max_(0, add(person, period, [source]))
        magi = tax_unit.sum(magi)
        # Form 1040 line 9 includes deductible losses. The model records
        # them separately from its positive gross income sources.
        if "loss_ald" in all_alds:
            magi -= tax_unit("loss_ald", period)
        # 2020 Pub. 970 Worksheet 6-1 line 2 subtracts Form 1040 line 10b,
        # the charitable deduction for non-itemizers, with the Schedule 1
        # adjustments (which this simplified MAGI leaves out).
        magi = magi - tax_unit("charitable_contributions_ald", period)
        p = parameters(period).gov.irs.deductions.tuition_and_fees
        joint = filing_status == filing_status.possible_values.JOINT
        # Form 8917 changes the cap only above each cutoff. Move the
        # input down one representable step to include equality at the cutoff.
        magi = max_(0, np.nextafter(magi.astype(np.float64), -np.inf))
        cap = where(joint, p.joint.calc(magi), p.non_joint.calc(magi))
        return where(separate, 0, min_(qualified_tuition_expenses, cap))
