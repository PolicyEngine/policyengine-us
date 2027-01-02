from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class mi_ccap_child_in_care(Variable):
    value_type = bool
    entity = Person
    label = "Child receives care for Michigan CDC"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/205.pdf#page=1",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/706.pdf#page=1",
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.mi.mdhhs.ccap.eligibility
        # Include 18-year-old dependents who can qualify under the student rule.
        age = each_age_in_month(person, period)
        is_older_dependent = (age < p.student_age_limit) & person(
            "is_tax_unit_dependent", year
        )
        child = (age < 18) | is_older_dependent
        has_hours = child & (person("childcare_hours_per_week", year) > 0)
        if has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        ):
            return has_hours | (person("pre_subsidy_childcare_expenses", year) > 0)

        # With a pooled bill and no hours, the people who share the bill are in
        # care. An 18-year-old shares it only if no one under 18 is in the unit.
        unit_bill = person.spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        shares_bill = person("shares_childcare_bill", year) & (unit_bill > 0)
        return where(person.spm_unit.any(has_hours), has_hours, shares_bill)
