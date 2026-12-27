from policyengine_us.model_api import *
from policyengine_us.tools.parameters import add_to_list_parameter


def create_end_child_poverty_act() -> Reform:
    class ecpa_adult_dependent_credit(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        unit = USD
        label = "End Child Poverty Act Adult Dependent Credit"

        def formula(tax_unit, period, parameters):
            person = tax_unit.members
            p = parameters(
                period
            ).gov.contrib.congress.tlaib.end_child_poverty_act.adult_dependent_credit
            # Adult dependent credit.
            dependent = person("is_tax_unit_dependent", period)
            adult = person("age", period) >= p.min_age
            return p.amount * tax_unit.sum(adult & dependent)

    class ecpa_filer_credit(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        unit = USD
        label = "End Child Poverty Act Filer Credit"
        reference = (
            "https://tlaib.house.gov/sites/tlaib.house.gov/files/EndChildPovertyAct.pdf"
        )

        def formula(tax_unit, period, parameters):
            # Filer credit.
            # Define eligibility based on age.
            age_head = tax_unit("age_head", period)
            age_spouse = tax_unit("age_spouse", period)
            p = parameters(
                period
            ).gov.contrib.congress.tlaib.end_child_poverty_act.filer_credit

            head_qualifies = (age_head >= p.eligibility.min_age) & (
                age_head <= p.eligibility.max_age
            )
            spouse_qualifies = (age_spouse >= p.eligibility.min_age) & (
                age_spouse <= p.eligibility.max_age
            )
            filer_credit_eligible = head_qualifies | spouse_qualifies
            # Get maximum amount.
            filing_status = tax_unit("filing_status", period)
            max_filer_credit = p.amount[filing_status]
            # Phase out.
            agi = tax_unit("adjusted_gross_income", period)
            phase_out_start = p.phase_out.start[filing_status]
            excess = max_(agi - phase_out_start, 0)
            reduction = excess * p.phase_out.rate
            # Compute final amount.
            return filer_credit_eligible * max_(max_filer_credit - reduction, 0)

    class ecpa_child_benefit(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "End Child Poverty Act Child Benefit"
        unit = USD

        def formula(tax_unit, period, parameters):
            person = tax_unit.members
            dependent = person("is_tax_unit_dependent", period)
            age = person("age", period)
            p_ecpa = parameters(
                period
            ).gov.contrib.congress.tlaib.end_child_poverty_act.child_benefit
            age_eligible = age < p_ecpa.age_limit
            eligible_dependent = dependent & age_eligible
            total_dependents = tax_unit.sum(eligible_dependent)
            state_group = tax_unit.household("state_group_str", period)
            p_fpg = parameters(period).gov.hhs.fpg
            amount = p_fpg.additional_person[state_group]

            return total_dependents * amount

    def modify_parameters(parameters):
        # The child benefit is a payment, so both income totals count it on
        # top of every baseline benefit.
        household = parameters.gov.household
        add_to_list_parameter(household.household_benefits, ["ecpa_child_benefit"])
        add_to_list_parameter(household.spm_unit_benefits, ["ecpa_child_benefit"])
        return parameters

    class income_tax_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "federal refundable income tax credits"
        unit = USD

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.irs.credits
            # The Economic Dignity version of this act puts the same two credits
            # on the list, so count each once if both are applied.
            own_credits = ["ecpa_filer_credit", "ecpa_adult_dependent_credit"]
            credits = list(dict.fromkeys([*p.refundable, *own_credits]))
            return add(tax_unit, period, credits) - tax_unit(
                "refundable_credits_denied_by_immigration_status", period
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(ecpa_adult_dependent_credit)
            self.update_variable(ecpa_filer_credit)
            self.update_variable(income_tax_refundable_credits)
            self.update_variable(ecpa_child_benefit)
            self.modify_parameters(modify_parameters)
            self.neutralize_variable("eitc")
            self.neutralize_variable("ctc")

    return reform


def create_end_child_poverty_act_reform(parameters, period, bypass: bool = False):
    if bypass or reform_is_active(
        parameters, period, "gov.contrib.congress.tlaib.end_child_poverty_act.in_effect"
    ):
        return create_end_child_poverty_act()
    return None


end_child_poverty_act = create_end_child_poverty_act_reform(None, None, bypass=True)
