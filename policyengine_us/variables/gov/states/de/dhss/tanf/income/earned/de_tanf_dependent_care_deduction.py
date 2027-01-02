from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    is_unit_member,
)


class de_tanf_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF dependent care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=6",
        "https://help.workworldapp.com/wwwebhelp/de_earned_income_disregards_tanf_and_ga.htm",
    )
    defined_for = StateCode.DE
    documentation = (
        "The care of a person outside the assistance unit isn't deducted if "
        "pre_subsidy_childcare_expenses shows whose care a cost is for. Enter it "
        "on the child who gets the care. A bill entered on a nondependent adult "
        "member who can care for themselves, or entered for the whole family, "
        "counts up to the maximum for the members."
    )

    def formula(spm_unit, period, parameters):
        # Per DSSM 4004.2(4): Dependent care as paid up to $200/month per
        # dependent child under age 2 and up to $175/month per dependent
        # child or incapacitated adult living in the home and receiving
        # TANF.
        p = parameters(period).gov.states.de.dhss.tanf.income.deductions

        person = spm_unit.members
        is_dependent = person("is_tax_unit_dependent", period)
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        age = person("age_in_month", period)

        # Calculate maximum deduction per care recipient based on age
        # In the due month only the mother receives TANF (DSSM 4010), so care for
        # the father doesn't count.
        father = person("de_tanf_is_unborn_child_father", period)
        couple = spm_unit.project(spm_unit("de_tanf_due_month_couple", period))
        is_member = is_unit_member(person, period, parameters) & ~(father & couple)
        care_recipient = (is_dependent | incapacitated_adult) & is_member
        max_per_person = p.dependent_care.calc(age)
        total_max = spm_unit.sum(max_per_person * care_recipient)

        # Cap at actual care expenses.
        childcare_expenses = spm_unit("childcare_expenses", period)
        year = period.this_year
        if has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        ):
            # Allocate the amount paid in proportion to the reported charges.
            cost = person("pre_subsidy_childcare_expenses", year)
            total_cost = spm_unit.sum(cost)
            # A reported zero (default -0.0) can still accompany paid adult care.
            free = (
                (cost == 0) & ~np.signbit(cost) & (person("care_expenses", period) <= 0)
            )
            # With nobody outside the unit, the payer's bill must cover a member.
            bill = (
                spm_unit.sum(
                    cost
                    * (
                        is_member
                        & person("is_adult", year)
                        & ~is_dependent
                        & ~incapacitated_adult
                    )
                )
                > 0
            )
            all_free = spm_unit.sum(care_recipient & ~free) == 0
            everybody_in = ~spm_unit.any(~is_member)
            free = free & ~spm_unit.project(bill & all_free & everybody_in)
            total_max = spm_unit.sum(max_per_person * care_recipient * ~free)
            share = cost / spm_unit.project(where(total_cost > 0, total_cost, 1))
            own_cost = spm_unit.project(childcare_expenses) * share
            # A member who needs no care can only report the family's bill.
            adult = person("is_adult", year)
            payer = is_member & adult & ~is_dependent & ~incapacitated_adult
            family_bill = spm_unit.sum(own_cost * payer)
            members_cost = family_bill + spm_unit.sum(
                min_(own_cost, max_per_person * care_recipient)
            )
            leaves_out = spm_unit.any(~is_member) & (total_cost > 0)
            childcare_expenses = where(leaves_out, members_cost, childcare_expenses)
        adult_care_expenses = spm_unit.sum(person("care_expenses", period) * is_member)

        return min_(childcare_expenses + adult_care_expenses, total_max)
