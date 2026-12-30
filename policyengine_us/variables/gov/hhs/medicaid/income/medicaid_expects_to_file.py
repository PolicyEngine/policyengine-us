from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_child_dependent import (
    meets_age_test_without_state_entries,
)


class medicaid_expects_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Expects to file a federal tax return for Medicaid household rules"
    documentation = (
        "From January 2014, 42 CFR 435.603(a)(2) and (f) make the expected "
        "return relevant to household composition. Entering false cannot "
        "undo a return the model says the tax unit files. A household that "
        "loses the earned income credit solely because a state entry shows "
        "part-time attendance still counts as expecting to file."
    )
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)"

    def formula(tax_unit, period, parameters):
        return tax_unit("tax_unit_is_filer", period)

    def formula_2014(tax_unit, period, parameters):
        expects = tax_unit("tax_unit_is_filer", period) | tax_unit(
            "medicaid_applicant_expects_to_file", period
        )
        if expects.all() or any(
            has_input_for_period(tax_unit.simulation, name, period)
            for name in ("tax_unit_is_filer", "eligible_for_refundable_credits", "eitc")
        ):
            return expects

        person = tax_unit.members
        lost_child = (
            person("is_tax_unit_dependent", period)
            & meets_age_test_without_state_entries(person, period, parameters)
            & ~person("is_qualifying_child_dependent", period)
        )
        if not lost_child.any():
            return expects

        # Below the filing threshold the EITC income ceiling does not bind.
        would_claim = tax_unit.any(
            lost_child
            & ~fails_child_relationship_test(person, period)
            & person("eitc_identification_accepted", period)
        )
        return expects | (
            would_claim
            & (tax_unit("eitc_earned_income", period) > 0)
            & tax_unit("eitc_investment_income_eligible", period)
            & tax_unit("filer_meets_eitc_identification_requirements", period)
            & tax_unit("eitc_marital_eligible", period)
            & tax_unit("filer_can_be_refunded_restricted_credits", period)
            & tax_unit("takes_up_eitc", period)
            & tax_unit("would_file_if_eligible_for_refundable_credit", period)
            & ~tax_unit(
                "head_or_spouse_is_qualifying_child_of_another_taxpayer", period
            )
        )
