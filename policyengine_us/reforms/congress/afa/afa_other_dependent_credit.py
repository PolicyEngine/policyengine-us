from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_core.periods import period as period_
from policyengine_core.periods import instant
import numpy as np


def create_afa_other_dependent_credit() -> Reform:
    class afa_specified_child(Variable):
        value_type = bool
        entity = Person
        label = "Specified child under the American Family Act"
        definition_period = YEAR
        reference = (
            "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=8",
            "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=9",
            "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=18",
        )
        documentation = (
            "Child who counts under the American Family Act. The bill's "
            "section 24A(c)(1) replaces the qualifying child with a "
            "'specified child' under 18, who lives with the taxpayer and "
            "receives their care. It has no relationship test, so an "
            "unrelated dependent child counts. Section 24A(e)(1) asks for the "
            "child's taxpayer identification number, not a Social Security "
            "number. Section 24A(c)(2) gives no specified children to a filer "
            "who is another taxpayer's specified child."
        )
        defined_for = "is_tax_unit_dependent"

        def formula(person, period, parameters):
            p = parameters(period).gov.contrib.congress.afa.ctc.amount
            under_age_limit = p.multiplier.calc(person("age", period)) > 0
            # Section 24A(c)(2) bars a filer under 18 whom someone else can
            # claim. Current law bars one of any age (IRC 152(b)(1)), but the
            # bill's child doesn't have to be a section 152 dependent. On a
            # joint return the other spouse can still have specified children.
            filer = person("is_tax_unit_head_or_spouse", period)
            specified_child_elsewhere = under_age_limit & person(
                "is_dependent_elsewhere_without_filing_exception", period
            )
            has_eligible_filer = person.tax_unit.any(filer & ~specified_child_elsewhere)
            return (
                under_age_limit
                & has_taxpayer_number(person, period)
                & has_eligible_filer
            )

    class ctc_individual_maximum(Variable):
        value_type = float
        entity = Person
        label = "CTC individual amount maximum"
        unit = USD
        documentation = (
            "What the American Family Act's two credits allow for this person "
            "before the income limits. Utah counts the people for whom the "
            "filer gets a federal credit under the law in force, so it follows "
            "the bill. Maine tests who qualifies under section 24 instead of "
            "reading these amounts."
        )
        definition_period = YEAR
        reference = (
            "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=2",
            "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=28",
        )

        def formula_2025(person, period, parameters):
            # Sections 24A(e)(2) and 24B(e) deny both credits to a filer with
            # no identification number.
            filer_has_tin = person.tax_unit(
                "filer_meets_ctc_identification_requirements", period
            )
            return filer_has_tin * add(
                person,
                period,
                [
                    "ctc_child_individual_maximum_arpa",
                    "other_dependent_credit_maximum",
                ],
            )

    class refundable_ctc_barred_by_section_911_exclusion(Variable):
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf"
        documentation = (
            "The American Family Act replaces section 24 from 2025 with "
            "section 24A, which does not bar refundability for section 911 "
            "claimants, including in Puerto Rico. Earlier years retain "
            "the current-law bar."
        )

        def formula_2025(tax_unit, period, parameters):
            # Section 2(c) ends old section 24 after 2024; sections 24A(d)
            # and 2(f)(1) provide refundability from 2025 without a sunset.
            # Keep this rule after the fully_refundable parameter expires.
            return False

    class other_dependent_credit(Variable):
        value_type = float
        entity = TaxUnit
        label = "Other Dependent Credit which is independent of the CTC"
        unit = USD
        documentation = "The standalone dependent credit in respect of this person."
        definition_period = YEAR
        # Section 24B(e) takes over section 24A(e)'s identification rules.
        defined_for = "filer_meets_ctc_identification_requirements"
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=30"

        def formula(tax_unit, period, parameters):
            maximum_amount = add(tax_unit, period, ["other_dependent_credit_maximum"])
            reduction = tax_unit("other_dependent_credit_phase_out", period)
            return max_(0, maximum_amount - reduction)

    class other_dependent_credit_maximum(Variable):
        value_type = float
        entity = Person
        label = "Other Dependent Credit Maximum"
        unit = USD
        definition_period = YEAR
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=29"

        def formula(person, period, parameters):
            p = parameters(period).gov.contrib.congress.afa
            is_dependent = person("is_tax_unit_dependent", period)
            age = person("age", period)
            is_child = p.ctc.amount.multiplier.calc(age) > 0
            is_adult_dependent = ~is_child & is_dependent
            has_tin = has_taxpayer_number(person, period)
            # Section 24B(c) takes section 152's dependents, and under IRC
            # 152(b)(1) a filer whom someone else can claim has none.
            filer_is_dependent = person.tax_unit(
                "head_or_spouse_is_dependent_elsewhere_without_filing_exception",
                period,
            )
            return (
                is_adult_dependent
                * has_tin
                * ~filer_is_dependent
                * p.other_dependent_credit.amount
            )

    class other_dependent_credit_phase_out(Variable):
        value_type = float
        entity = TaxUnit
        label = "Other Dependent Credit Phase-Out"
        unit = USD
        definition_period = YEAR
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf"

        def formula(tax_unit, period, parameters):
            # TCJA's phase-out changes are purely parametric so don't require
            # structural reform.

            # The ARPA CTC has two phase-outs: the original, and a new phase-out
            # applying before and only to the increase in the maximum CTC under ARPA.

            # Start with the normal phase-out.
            income = tax_unit("adjusted_gross_income", period)
            p = parameters(period).gov.contrib.congress.afa.ctc.phase_out
            filing_status = tax_unit("filing_status", period)
            phase_out_threshold = p.threshold.higher[filing_status]
            excess = max_(0, income - phase_out_threshold)
            increments = np.ceil(excess / p.increment)
            return increments * p.amount

    class ctc_lower_phase_out(Variable):
        value_type = float
        entity = TaxUnit
        label = "CTC reduction from income"
        unit = USD
        documentation = "Reduction of the total CTC due to income."
        definition_period = YEAR
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf"

        def formula(tax_unit, period, parameters):
            # TCJA's phase-out changes are purely parametric so don't require
            # structural reform.

            # The ARPA CTC has two phase-outs: the original, and a new phase-out
            # applying before and only to the increase in the maximum CTC under ARPA.

            # Start with the normal phase-out.
            income = tax_unit("adjusted_gross_income", period)
            p = parameters(period).gov.contrib.congress.afa.ctc.phase_out
            filing_status = tax_unit("filing_status", period)
            lower_threshold = p.threshold.lower[filing_status]
            excess = max_(0, income - lower_threshold)
            increments = np.ceil(excess / p.increment)
            return increments * p.amount

    class ctc_higher_phase_out(Variable):
        value_type = float
        entity = TaxUnit
        label = "CTC reduction from income"
        unit = USD
        documentation = "Reduction of the total CTC due to income."
        definition_period = YEAR
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf"

        def formula(tax_unit, period, parameters):
            # TCJA's phase-out changes are purely parametric so don't require
            # structural reform.

            # The ARPA CTC has two phase-outs: the original, and a new phase-out
            # applying before and only to the increase in the maximum CTC under ARPA.

            # Start with the normal phase-out.
            income = tax_unit("adjusted_gross_income", period)
            p = parameters(period).gov.contrib.congress.afa.ctc.phase_out
            filing_status = tax_unit("filing_status", period)
            lower_threshold = p.threshold.higher[filing_status]
            excess = max_(0, income - lower_threshold)
            increments = np.ceil(excess / p.increment)
            return increments * p.amount

    class refundable_ctc(Variable):
        value_type = float
        entity = TaxUnit
        label = "refundable CTC"
        unit = USD
        documentation = "The portion of the Child Tax Credit that is refundable."
        definition_period = YEAR
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf"

        def formula(tax_unit, period, parameters):
            # This line corresponds to "the credit which would be allowed under this section [the CTC section]"
            # without regard to this subsection [the refundability section] and the limitation under
            # section 26(a) [the section that limits the amount of the non-refundable CTC to tax liability].
            # This is the full CTC. This is then limited to the maximum refundable amount per child as per the
            # TCJA provision.

            ctc = parameters(period).gov.irs.credits.ctc

            maximum_amount = tax_unit("ctc_refundable_maximum", period)
            total_ctc = tax_unit("ctc", period)

            if ctc.refundable.fully_refundable:
                reduction = tax_unit("ctc_lower_phase_out", period)
                p = parameters(period).gov.contrib.congress.afa.ctc.phase_out
                # Proposed section 24A has no filer SSN rule, so the floor
                # counts children without the federal filer test.
                qualifying_children = add(
                    tax_unit,
                    period,
                    ["afa_specified_child"],
                )
                lower_floor = p.lower_floor * qualifying_children
                capped_credit = min_(lower_floor, maximum_amount)
                reduced_max_amount_lower = max_(
                    capped_credit, maximum_amount - reduction
                )
                higher_reduction = tax_unit("ctc_higher_phase_out", period)
                reduced_max_amount = max_(
                    0, reduced_max_amount_lower - higher_reduction
                )
                return min_(reduced_max_amount, total_ctc)

            maximum_refundable_ctc = min_(maximum_amount, total_ctc)

            phase_in = tax_unit("ctc_phase_in", period)
            limiting_tax = tax_unit("ctc_limiting_tax_liability", period)
            ctc_capped_by_tax = min_(total_ctc, limiting_tax)
            ctc_capped_by_increased_tax = min_(total_ctc, limiting_tax + phase_in)
            amount_ctc_would_increase = ctc_capped_by_increased_tax - ctc_capped_by_tax
            refundable_amount = min_(maximum_refundable_ctc, amount_ctc_would_increase)
            barred = tax_unit("refundable_ctc_barred_by_section_911_exclusion", period)
            return where(barred, 0, refundable_amount)

    class ctc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Child Tax Credit"
        unit = USD
        documentation = "Total value of the non-refundable and refundable portions of the Child Tax Credit."
        definition_period = YEAR
        # Section 24A(e)(2): no credit if the taxpayer's identification number
        # was issued after the due date for the return.
        defined_for = "filer_meets_ctc_identification_requirements"
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=18"

        def formula(tax_unit, period, parameters):
            maximum_amount = add(
                tax_unit, period, ["ctc_child_individual_maximum_arpa"]
            )
            reduction = tax_unit("ctc_lower_phase_out", period)
            p = parameters(period).gov.contrib.congress.afa.ctc.phase_out
            # Proposed section 24A has no filer SSN rule, so the floor counts
            # children without the federal filer test.
            qualifying_children = add(
                tax_unit,
                period,
                ["afa_specified_child"],
            )
            lower_floor = p.lower_floor * qualifying_children
            reduced_max_amount_lower = max_(lower_floor, maximum_amount - reduction)
            higher_reduction = tax_unit("ctc_higher_phase_out", period)
            return max_(0, reduced_max_amount_lower - higher_reduction)

    class ctc_child_individual_maximum_arpa(Variable):
        value_type = float
        entity = Person
        label = "CTC maximum amount (child under ARPA)"
        unit = USD
        documentation = "The CTC entitlement in respect of this person as a child, under the American Rescue Plan Act."
        definition_period = YEAR
        # The amount and the $2,000 floor count the same children.
        defined_for = "afa_specified_child"
        reference = "https://www.bennet.senate.gov/wp-content/uploads/2025/04/American-Family-Act-2025.pdf#page=8"

        def formula(person, period, parameters):
            p = parameters(period).gov.contrib.congress.afa.ctc.amount
            base_amount = p.base
            age = person("age", period)
            multiplier = p.multiplier.calc(age)
            pre_baby_bonus_amount = base_amount * multiplier
            is_baby = age < 1
            monthly_base_amount = base_amount / MONTHS_IN_YEAR
            baby_bonus = (
                monthly_base_amount * p.baby_bonus - monthly_base_amount * multiplier
            )
            baby_bonus_amount = baby_bonus * is_baby
            return pre_baby_bonus_amount + baby_bonus_amount

    def modify_parameters(parameters):
        credits = parameters.gov.irs.credits
        # The baseline order of gov.irs.credits.non_refundable, with the
        # separate other dependent credit in the Child Tax Credit's place.
        credits_before_residential_clean_energy = [
            "foreign_tax_credit",
            "cdcc",
            "elderly_disabled_credit",
            "non_refundable_american_opportunity_credit",
            "lifetime_learning_credit",
            "savers_credit",
            "energy_efficient_home_improvement_credit",
            "used_clean_vehicle_credit",
            "new_clean_vehicle_credit",
            "other_dependent_credit",
        ]
        credits.non_refundable.update(
            start=instant("2025-01-01"),
            stop=instant("2039-12-31"),
            value=credits_before_residential_clean_energy
            + ["residential_clean_energy_credit"],
        )
        # 26 U.S.C. 25D(c) orders the residential clean energy credit after
        # every other credit, including the separate other dependent credit.
        for preceding_credits in (
            credits.ctc_tax_liability_limit.preceding_credits,
            credits.residential_clean_energy.preceding_credits,
        ):
            preceding_credits.update(
                start=instant("2025-01-01"),
                stop=instant("2039-12-31"),
                value=credits_before_residential_clean_energy,
            )
        parameters.gov.irs.credits.ctc.refundable.fully_refundable.update(
            start=instant("2025-01-01"),
            stop=instant("2039-12-31"),
            value=True,
        )
        parameters.gov.irs.credits.ctc.amount.base[1].threshold.update(
            start=instant("2025-01-01"),
            stop=instant("2039-12-31"),
            value=18,
        )
        parameters.gov.irs.credits.ctc.amount.adult_dependent.update(
            start=instant("2025-01-01"),
            stop=instant("2039-12-31"),
            value=0,
        )
        return parameters

    class reform(Reform):
        def apply(self):
            self.update_variable(afa_specified_child)
            self.update_variable(ctc_individual_maximum)
            self.update_variable(other_dependent_credit_maximum)
            self.update_variable(other_dependent_credit_phase_out)
            self.update_variable(other_dependent_credit)
            self.update_variable(ctc_lower_phase_out)
            self.update_variable(ctc_higher_phase_out)
            self.update_variable(ctc)
            self.update_variable(refundable_ctc_barred_by_section_911_exclusion)
            self.update_variable(refundable_ctc)
            self.update_variable(ctc_child_individual_maximum_arpa)
            self.modify_parameters(modify_parameters)

    return reform


def create_afa_other_dependent_credit_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_afa_other_dependent_credit()

    p = parameters.gov.contrib.congress.afa
    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p.in_effect(current_period):
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_afa_other_dependent_credit()
    else:
        return None


afa_other_dependent_credit = create_afa_other_dependent_credit_reform(
    None, None, bypass=True
)
