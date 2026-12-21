from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.variables.gov.states.ga.tax.income.credits.ctc.ga_ctc import (
    ga_ctc as baseline_ga_ctc,
)
from policyengine_us.variables.gov.states.ga.tax.income.credits.ga_itemizer_credit import (
    ga_itemizer_credit as baseline_ga_itemizer_credit,
)
from policyengine_us.variables.gov.states.ga.tax.income.ga_non_refundable_credits import (
    ga_non_refundable_credits as baseline_ga_non_refundable_credits,
)
from policyengine_us.variables.gov.states.ga.tax.income.deductions.ga_deductions import (
    ga_deductions as baseline_ga_deductions,
)
from policyengine_us.variables.gov.states.ga.tax.income.deductions.ga_standard_deduction import (
    ga_standard_deduction as baseline_ga_standard_deduction,
)
from policyengine_us.variables.gov.states.ga.tax.income.ga_income_tax_before_non_refundable_credits import (
    ga_income_tax_before_non_refundable_credits as baseline_ga_income_tax_before_non_refundable_credits,
)
from policyengine_us.variables.gov.states.tax.income.non_refundable_credit_cap import (
    ordered_capped_state_non_refundable_credits,
)


def sb520_non_refundable_credits(period, parameters):
    """Georgia's ordered nonrefundable credits without the child tax credit.

    SB 520 makes the child tax credit refundable, so it is paid with the
    refundable credits and must not also count against tax liability here.
    """
    ordered_credits = parameters(period).gov.states.ga.tax.income.credits.non_refundable
    return [credit for credit in ordered_credits if credit != "ga_ctc"]


def create_ga_sb520() -> Reform:
    class ga_standard_deduction(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia standard deduction"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA
        reference = (
            "https://www.legis.ga.gov/api/legislation/document/20252026/242809#page=5",
        )

        def formula(tax_unit, period, parameters):
            p_sb520 = parameters(period).gov.contrib.states.ga.sb520
            if not p_sb520.in_effect:
                return baseline_ga_standard_deduction.formula(
                    tax_unit, period, parameters
                )
            p = p_sb520.deductions.standard
            filing_status = tax_unit("filing_status", period)
            agi = tax_unit("adjusted_gross_income", period)
            excess_income = max_(agi - p.phase_out.threshold[filing_status], 0)
            phase_out_amount = excess_income * p.phase_out.rate
            return max_(p.amount[filing_status] - phase_out_amount, 0)

    class ga_deductions(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia deductions"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA
        reference = (
            # SB 520 Section 4 eliminates itemized deduction option
            "https://www.legis.ga.gov/api/legislation/document/20252026/242809#page=5",
        )

        def formula(tax_unit, period, parameters):
            p_sb520 = parameters(period).gov.contrib.states.ga.sb520
            if not p_sb520.in_effect:
                return baseline_ga_deductions.formula(tax_unit, period, parameters)
            # SB 520 Section 4 eliminates the option to itemize - standard deduction only
            return tax_unit("ga_standard_deduction", period)

    class ga_ctc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia Child Tax Credit"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA
        reference = (
            "https://www.legis.ga.gov/api/legislation/document/20252026/242809#page=6",
        )

        def formula(tax_unit, period, parameters):
            p_sb520 = parameters(period).gov.contrib.states.ga.sb520
            if not p_sb520.in_effect:
                return baseline_ga_ctc.formula(tax_unit, period, parameters)
            # SB 520 preserves the baseline GA CTC child test (under 6) and makes
            # the credit refundable, so tax liability does not limit it.
            eligible_children = add(tax_unit, period, ["ga_ctc_eligible_child"])
            return eligible_children * p_sb520.credits.ctc.amount

    class ga_itemizer_credit(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia itemizer tax credit"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA
        reference = (
            # O.C.G.A. 48-7-27.1(a), added by SB 56 (2023), Section 2-5
            "https://www.legis.ga.gov/api/legislation/document/20232024/220219#page=10",
            # SB 520 Section 4 strikes the election to itemize
            "https://www.legis.ga.gov/api/legislation/document/20252026/242809#page=5",
        )

        def formula(tax_unit, period, parameters):
            p_sb520 = parameters(period).gov.contrib.states.ga.sb520
            if not p_sb520.in_effect:
                return baseline_ga_itemizer_credit.formula(tax_unit, period, parameters)
            # The $300 credit goes to an "eligible itemizer": a resident who
            # makes the Georgia election to itemize under O.C.G.A.
            # 48-7-27(a)(1)(A) (48-7-27.1(a)). SB 520 Section 4 strikes that
            # election, so no one qualifies while the bill is in effect, though
            # the bill leaves 48-7-27.1 in place. The fiscal note also says the
            # bill would effectively end the credit.
            return 0

    class ga_eitc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia Earned Income Tax Credit"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA
        reference = (
            "https://www.legis.ga.gov/api/legislation/document/20252026/242809#page=6",
        )

        def formula(tax_unit, period, parameters):
            p_sb520 = parameters(period).gov.contrib.states.ga.sb520
            if not p_sb520.in_effect:
                return 0
            return tax_unit("eitc", period) * p_sb520.credits.eitc.match

    class ga_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia refundable credits"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA

        def formula(tax_unit, period, parameters):
            credits = list(
                parameters(period).gov.states.ga.tax.income.credits.refundable
            )
            if parameters(period).gov.contrib.states.ga.sb520.in_effect:
                credits += ["ga_ctc", "ga_eitc"]
            return add(tax_unit, period, credits)

    class ga_non_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia non-refundable credits"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA

        def formula(tax_unit, period, parameters):
            p_sb520 = parameters(period).gov.contrib.states.ga.sb520
            if not p_sb520.in_effect:
                return baseline_ga_non_refundable_credits.formula(
                    tax_unit, period, parameters
                )
            return ordered_capped_state_non_refundable_credits(
                tax_unit,
                period,
                sb520_non_refundable_credits(period, parameters),
                "ga_income_tax_before_non_refundable_credits",
            )

    class ga_income_tax_before_non_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        label = "Georgia income tax before non-refundable credits"
        unit = USD
        definition_period = YEAR
        defined_for = StateCode.GA
        reference = (
            "https://www.legis.ga.gov/api/legislation/document/20252026/242809#page=3",
            # Fiscal note of 1 April 2026: the new rates start in tax year 2027
            "https://opb.georgia.gov/document/fiscal-notes-2026/lc-44-3458/download",
        )

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.states.ga.sb520.brackets
            # SB 520 Section 1 strikes the whole flat-rate schedule in O.C.G.A.
            # 48-7-20(a.1) and sets rates only "on and after January 1, 2027",
            # while Section 11 applies the Act to taxable years from 2026. Read
            # literally, 2026 would have no rate. The fiscal note, which says it
            # confirmed the intent with the sponsor, starts the new rates in
            # tax year 2027, so this keeps current law's rate until then, and
            # wherever the bill's rates are off.
            if not p.in_effect:
                return baseline_ga_income_tax_before_non_refundable_credits.formula(
                    tax_unit, period, parameters
                )
            filing_status = tax_unit("filing_status", period)
            status = filing_status.possible_values
            income = tax_unit("ga_taxable_income", period)
            return select(
                [
                    filing_status == status.SINGLE,
                    filing_status == status.SEPARATE,
                    filing_status == status.JOINT,
                    filing_status == status.HEAD_OF_HOUSEHOLD,
                    filing_status == status.SURVIVING_SPOUSE,
                ],
                [
                    p.single.calc(income),
                    p.separate.calc(income),
                    p.joint.calc(income),
                    p.head_of_household.calc(income),
                    p.surviving_spouse.calc(income),
                ],
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(ga_standard_deduction)
            self.update_variable(ga_deductions)
            self.update_variable(ga_ctc)
            self.update_variable(ga_itemizer_credit)
            self.update_variable(ga_eitc)
            self.update_variable(ga_refundable_credits)
            self.update_variable(ga_non_refundable_credits)
            self.update_variable(ga_income_tax_before_non_refundable_credits)

    return reform


def create_ga_sb520_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_ga_sb520()

    p_sb520 = parameters.gov.contrib.states.ga.sb520

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        p_at_period = p_sb520(current_period)
        if p_at_period.in_effect or p_at_period.brackets.in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_ga_sb520()
    else:
        return None


ga_sb520 = create_ga_sb520_reform(None, None, bypass=True)
