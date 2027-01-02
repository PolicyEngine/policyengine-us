from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.individual_shared_responsibility.individual_shared_responsibility_household_income import (
    input_rows,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def keeps_stored_classification(person, period):
    """Whose stored child classification counts for the month.

    Once somebody enters one, Core stores false for everybody who didn't, also
    in other homes. Those people take the calculated condition instead.
    """
    entered = reported(person, "is_aca_family_tier_dependent_child", period)
    if entered.any():
        return entered
    return np.ones(person.count, dtype=bool)


def family_tier_child_condition(person, period, parameters):
    """The family-tier dependent-child test without the premium condition."""
    p = parameters(period).gov.aca
    age = person("age_in_month", period)
    is_tax_dependent = person("is_tax_unit_dependent", period)
    under_child_only_age = age <= p.slcsp.max_child_age
    under_age_threshold = age < p.family_tier_dependent_child_age_threshold
    # Inferred partners can be siblings on a child-only policy. Only an
    # entered marriage or supplied couple roles establish adult status.
    year = period.this_year
    couple = person.tax_unit("tax_unit_roles_supplied", year)
    if couple.any():
        # A joint return is the only status with head_spouse_count == 2.
        # Without either input, use the joint test directly. Calculating
        # every filing status would require retirement limits missing in 2014.
        if has_input_for_period(
            person.simulation, "head_spouse_count", year
        ) or has_input_for_period(person.simulation, "filing_status", year):
            couple = couple & (person.tax_unit("head_spouse_count", year) == 2)
        else:
            couple = couple & person.tax_unit("tax_unit_married", year)
    if input_rows(person.marital_unit.reference_entity):
        couple = couple | (person.marital_unit.nb_persons() == 2)
    adult_partner = couple & person("is_tax_unit_head_or_spouse", year)
    return (
        under_child_only_age
        | (is_tax_dependent & under_age_threshold)
        | person("is_aca_ny_age_29_dependent_child", period)
    ) & ~adult_partner


def family_tier_child_condition_for_policy(person, period, parameters):
    """Child classification for the enrollees of the whole Marketplace policy.

    The public predicate, supplied or calculated, includes premium payment,
    so it classifies premium payers. An enrolled child who adds no age-rated
    premium to the policy takes the child condition without the premium
    condition, so a supplied false that reflects only nonpayment does not
    make that child an adult.
    """
    return where(
        person("pays_aca_premium", period.this_year)
        & keeps_stored_classification(person, period),
        person("is_aca_family_tier_dependent_child", period),
        family_tier_child_condition(person, period, parameters),
    )


def family_tier_child_condition_for_enrollee(person, period, parameters):
    """Preserve supplied child classifications when repricing enrollees.

    The public predicate includes premium payment. A supplied predicate
    takes precedence for the enrollee who has it in that month, payer or not.
    Otherwise use the calculated predicate for payers and the uncapped child
    condition for enrolled children who add no age-rated premium to the policy.
    """
    name = "is_aca_family_tier_dependent_child"
    if has_input_for_period(person.simulation, name, period):
        return where(
            keeps_stored_classification(person, period),
            person(name, period),
            family_tier_child_condition(person, period, parameters),
        )
    return family_tier_child_condition_for_policy(person, period, parameters)


class is_aca_family_tier_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Person is a dependent child for ACA family tier premiums"
    definition_period = MONTH

    def formula(person, period, parameters):
        return person("pays_aca_premium", period) & family_tier_child_condition(
            person, period, parameters
        )
