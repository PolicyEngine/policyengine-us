from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)


class mi_home_heating_credit_eligible_rate(Variable):
    value_type = float
    entity = TaxUnit
    label = "Eligible for the Michigan home heating credit"
    definition_period = YEAR
    defined_for = StateCode.MI

    def formula(tax_unit, period, parameters):
        tax_unit_size = tax_unit("tax_unit_size", period)
        person = tax_unit.members
        dependent_elsewhere = person("claimed_as_dependent_on_another_return", period)
        ft_student = person("is_full_time_student", period)

        # The income limit for an unrelated dependent starts in 2015 here.
        excluded = np.zeros(person.count, dtype=bool)
        if period.start.year >= 2015:
            excluded = unclaimable_unrelated_person(person, period, parameters)
        eligible_person = ~excluded & ~(ft_student & dependent_elsewhere)
        eligible_people = tax_unit.sum(eligible_person)
        # The heating credit is prorated based on the number of eligible people
        # in the tax unit.
        prorate_fraction = np.zeros_like(eligible_people)
        mask = eligible_people > 0
        counted_people = tax_unit_size - tax_unit.sum(excluded)
        prorate_fraction[mask] = eligible_people[mask] / counted_people[mask]
        return prorate_fraction
