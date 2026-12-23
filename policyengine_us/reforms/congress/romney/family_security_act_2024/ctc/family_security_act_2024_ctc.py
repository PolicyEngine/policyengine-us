from policyengine_us.model_api import *
from policyengine_core.periods import period as period_


def create_family_security_act_2024_ctc() -> Reform:
    class ctc_phase_in_rate(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        unit = "/1"
        label = "Child Tax Credit phase-in rate"

        def formula(tax_unit, period, parameters):
            income = tax_unit("adjusted_gross_income", period)
            p = parameters(
                period
            ).gov.contrib.congress.romney.family_security_act_2_0.ctc.phase_in
            return min_(income / p.income_phase_in_end, 1)

    class ctc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Child Tax Credit"
        unit = USD
        documentation = "Total value of the non-refundable and refundable portions of the Child Tax Credit."
        definition_period = YEAR
        # The bill's identification rule is in ctc_qualifying_child, through
        # filer_meets_child_ctc_identification_requirements below.
        defined_for = None
        reference = (
            "https://www.law.cornell.edu/uscode/text/26/24#a",
            "https://www.govinfo.gov/content/pkg/BILLS-118s5256is/pdf/BILLS-118s5256is.pdf#page=5",
        )

        def formula(tax_unit, period, parameters):
            maximum_amount = tax_unit("ctc_maximum_with_arpa_addition", period)
            phase_in_rate = tax_unit("ctc_phase_in_rate", period)
            phased_in_max_amont = maximum_amount * phase_in_rate
            reduction = tax_unit("ctc_phase_out", period)
            return max_(0, phased_in_max_amont - reduction)

    class filer_meets_child_ctc_identification_requirements(Variable):
        value_type = bool
        entity = TaxUnit
        definition_period = YEAR
        label = "Filer meets child CTC identification requirements"
        reference = "https://www.govinfo.gov/content/pkg/BILLS-118s5256is/pdf/BILLS-118s5256is.pdf#page=5"

        def formula(tax_unit, period, parameters):
            # Section 24(e)(1)(A) as the bill writes it asks for the filer's
            # Social Security number, or one spouse's on a joint return. It
            # asks nothing of the other spouse.
            person = tax_unit.members
            head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            has_valid_ssn = person("meets_ctc_identification_requirements", period)
            return tax_unit.any(head_or_spouse & has_valid_ssn)

    class pregnant_mothers_credit(Variable):
        value_type = float
        entity = TaxUnit
        label = "Pregnant Mothers Credit"
        unit = USD
        definition_period = YEAR
        reference = "https://www.govinfo.gov/content/pkg/BILLS-118s5256is/pdf/BILLS-118s5256is.pdf"

        def formula(tax_unit, period, parameters):
            p = parameters(
                period
            ).gov.contrib.congress.romney.family_security_act_2024.pregnant_mothers_credit
            age = tax_unit.members("age", period)
            phase_in_rate = tax_unit("pregnant_mothers_credit_phase_in_rate", period)
            reduction = tax_unit("ctc_phase_out", period)
            maximum_amount = tax_unit.sum(p.amount.calc(age))
            phased_in_max_amount = maximum_amount * phase_in_rate
            return max_(phased_in_max_amount - reduction, 0)

    class pregnant_mothers_credit_phase_in_rate(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        unit = "/1"
        label = "Pregnant mothers credit phase-in rate"
        reference = "https://www.govinfo.gov/content/pkg/BILLS-118s5256is/pdf/BILLS-118s5256is.pdf"

        def formula(tax_unit, period, parameters):
            income = tax_unit("adjusted_gross_income", period)
            p = parameters(
                period
            ).gov.contrib.congress.romney.family_security_act_2024.pregnant_mothers_credit
            return min_(income / p.income_phase_in_end, 1)

    class ctc_child_individual_maximum(Variable):
        value_type = float
        entity = Person
        label = "CTC maximum amount (child)"
        unit = USD
        documentation = "The CTC entitlement in respect of this person as a child."
        definition_period = YEAR
        reference = (
            "https://www.law.cornell.edu/uscode/text/26/24#a",
            "https://www.law.cornell.edu/uscode/text/26/24#h",
            "https://www.law.cornell.edu/uscode/text/26/24#i",
        )
        defined_for = "is_tax_unit_dependent"

        def formula(person, period, parameters):
            age = person("age", period)
            qualifying_child = person("ctc_qualifying_child", period)
            p = parameters(
                period
            ).gov.contrib.congress.romney.family_security_act_2_0.ctc
            return qualifying_child * p.base.calc(age)

    class ctc_qualifying_children(Variable):
        value_type = int
        entity = TaxUnit
        label = "CTC-qualifying children"
        documentation = "Count of children that qualify for the Child Tax Credit"
        definition_period = YEAR
        reference = "https://www.law.cornell.edu/uscode/text/26/24#c"

        def formula(tax_unit, period, parameters):
            total_children = tax_unit.sum(
                tax_unit.members("ctc_qualifying_child", period)
            )
            p = parameters(
                period
            ).gov.contrib.congress.romney.family_security_act_2_0.ctc
            return min_(total_children, p.child_cap)

    class income_tax_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "federal refundable income tax credits"
        unit = USD

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.irs.credits
            previous_credits = add(tax_unit, period, p.refundable) - tax_unit(
                "refundable_credits_denied_by_immigration_status", period
            )
            pregnant_mothers_credit = tax_unit("pregnant_mothers_credit", period)
            return pregnant_mothers_credit + previous_credits

    class reform(Reform):
        def apply(self):
            self.update_variable(ctc_phase_in_rate)
            self.update_variable(filer_meets_child_ctc_identification_requirements)
            self.update_variable(ctc)
            self.update_variable(ctc_qualifying_children)
            self.update_variable(ctc_child_individual_maximum)
            self.update_variable(income_tax_refundable_credits)
            self.update_variable(pregnant_mothers_credit_phase_in_rate)
            self.update_variable(pregnant_mothers_credit)

    return reform


def create_family_security_act_2024_ctc_reform(
    parameters, period, bypass: bool = False
):
    if bypass:
        return create_family_security_act_2024_ctc()

    # Check each year of the lookahead window
    p = parameters.gov.contrib.congress.romney.family_security_act_2_0.ctc
    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).apply_ctc_structure:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_family_security_act_2024_ctc()
    else:
        return None


family_security_act_2024_ctc = create_family_security_act_2024_ctc_reform(
    None, None, bypass=True
)
