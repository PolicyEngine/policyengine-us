from policyengine_us.model_api import *
from policyengine_us.tools.parameters import add_to_list_parameter


def create_ecpa_only() -> Reform:
    class ecpa_child_benefit(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "End Child Poverty Act child benefit"
        unit = USD
        documentation = "Universal child benefit under the End Child Poverty Act"
        reference = "placeholder - bill not yet introduced"

        def formula(person, period, parameters):
            p = parameters(
                period
            ).gov.contrib.congress.tlaib.economic_dignity_for_all_agenda.end_child_poverty_act

            age = person("age", period)
            is_eligible = age < p.child_benefit.age_limit

            # Use FPG additional_person amount (CONTIGUOUS_US for all states), rounded to nearest $10
            p_fpg = parameters(period).gov.hhs.fpg
            fpg_amount = p_fpg.additional_person.CONTIGUOUS_US
            amount = round(fpg_amount / 10) * 10

            return is_eligible * amount

    class ecpa_adult_dependent_credit(Variable):
        value_type = float
        entity = Person
        definition_period = YEAR
        label = "End Child Poverty Act adult dependent credit"
        unit = USD
        documentation = "Credit for adult dependents under the End Child Poverty Act"
        reference = "placeholder - bill not yet introduced"

        def formula(person, period, parameters):
            p = parameters(
                period
            ).gov.contrib.congress.tlaib.economic_dignity_for_all_agenda.end_child_poverty_act

            age = person("age", period)
            is_dependent = person("is_tax_unit_dependent", period)

            is_eligible = (age >= p.adult_dependent_credit.min_age) & is_dependent

            return is_eligible * p.adult_dependent_credit.amount

    class ecpa_filer_credit(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "End Child Poverty Act filer credit"
        unit = USD
        documentation = (
            "Filer credit under the End Child Poverty Act for eligible tax filers"
        )
        reference = "placeholder - bill not yet introduced"

        def formula(tax_unit, period, parameters):
            p = parameters(
                period
            ).gov.contrib.congress.tlaib.economic_dignity_for_all_agenda.end_child_poverty_act

            person = tax_unit.members
            age = person("age", period)

            is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)

            is_eligible_age = (age >= p.filer_credit.eligibility.min_age) & (
                age < p.filer_credit.eligibility.max_age
            )
            is_eligible_filer = is_head_or_spouse & is_eligible_age

            has_eligible_filer = tax_unit.any(is_eligible_filer)

            filing_status = tax_unit("filing_status", period)
            amount = p.filer_credit.amount[filing_status]

            agi = tax_unit("adjusted_gross_income", period)
            excess_agi = max_(agi - p.filer_credit.phase_out.start[filing_status], 0)
            phase_out = excess_agi * p.filer_credit.phase_out.rate

            phased_out_amount = max_(amount - phase_out, 0)

            return has_eligible_filer * phased_out_amount

    def modify_parameters(parameters):
        # The child benefit is a payment, so both income totals count it on
        # top of every baseline benefit.
        household = parameters.gov.household
        add_to_list_parameter(household.household_benefits, ["ecpa_child_benefit"])
        add_to_list_parameter(household.spm_unit_benefits, ["ecpa_child_benefit"])
        # The reform stops paying the EITC and the refundable CTC, so filers
        # without a qualified status can lose only the third credit.
        parameters.gov.irs.credits.refund_requires_qualified_status.update(
            start="2026-01-01", value=["refundable_american_opportunity_credit"]
        )
        return parameters

    class income_tax_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "federal refundable income tax credits"
        unit = USD

        def formula(tax_unit, period, parameters):
            # Get standard refundable credits, excluding EITC and refundable CTC (ECPA replaces them)
            standard_credits = parameters(period).gov.irs.credits.refundable

            CREDITS = [
                c for c in standard_credits if c not in ["eitc", "refundable_ctc"]
            ]

            base_credits = add(tax_unit, period, CREDITS) if CREDITS else 0

            # Add ECPA credits
            ecpa_filer = tax_unit("ecpa_filer_credit", period)
            ecpa_adult_dep = add(tax_unit, period, ["ecpa_adult_dependent_credit"])
            denied = tax_unit("refundable_credits_denied_by_immigration_status", period)
            return base_credits - denied + ecpa_filer + ecpa_adult_dep

    class income_tax_non_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "federal non-refundable income tax credits"
        unit = USD

        def formula(tax_unit, period, parameters):
            # Get the base list of non-refundable credits from parameters
            p = parameters(period).gov.irs.credits
            base_credits = list(p.non_refundable)

            # ECPA removes non_refundable_ctc from the list
            CREDITS = [c for c in base_credits if c != "non_refundable_ctc"]

            return add(tax_unit, period, CREDITS)

    class reform(Reform):
        def apply(self):
            # Update only ECPA variables
            self.update_variable(ecpa_child_benefit)
            self.update_variable(ecpa_adult_dependent_credit)
            self.update_variable(ecpa_filer_credit)
            self.update_variable(income_tax_refundable_credits)
            self.update_variable(income_tax_non_refundable_credits)
            self.modify_parameters(modify_parameters)

    return reform


end_child_poverty_act = create_ecpa_only()


def create_end_child_poverty_act_reform(parameters, period, bypass: bool = False):
    """Auto-application function for structural reforms."""
    if bypass:
        return create_ecpa_only()

    from policyengine_core.periods import period as period_

    p = parameters.gov.contrib.congress.tlaib.economic_dignity_for_all_agenda

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).end_child_poverty_act.in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_ecpa_only()
    else:
        return None
