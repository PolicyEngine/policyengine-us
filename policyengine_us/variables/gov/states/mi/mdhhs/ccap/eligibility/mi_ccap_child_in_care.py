from policyengine_us.model_api import *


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
        is_child = person("is_child", year)
        is_older_dependent = (person("age", year) < p.student_age_limit) & person(
            "is_tax_unit_dependent", year
        )
        has_hours = (is_child | is_older_dependent) & (
            person("childcare_hours_per_week", year) > 0
        )
        # A positive bill is evidence of care when the unit reports no hours.
        has_bill = person("pre_subsidy_childcare_expenses", year) > 0
        return where(person.spm_unit.any(has_hours), has_hours, has_bill)
