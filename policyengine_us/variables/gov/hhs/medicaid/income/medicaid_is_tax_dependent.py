from policyengine_us.model_api import *


class medicaid_is_tax_dependent(Variable):
    value_type = bool
    entity = Person
    label = (
        "Expected to be claimed as a tax dependent for Medicaid MAGI household rules"
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(2)"

    def formula(person, period, parameters):
        # Under 42 CFR 435.603(f)(2), a unit that told Medicaid it will
        # file expects to claim its listed dependents. Otherwise test the
        # proposed claim. Claims on other returns stand on their own.
        reported_filing = person.tax_unit("medicaid_applicant_expects_to_file", period)
        proposed = person("is_tax_unit_dependent", period) & (
            reported_filing
            | person("is_irs_qualifying_child", period)
            | person("is_qualifying_relative_dependent", period)
        )
        return (
            proposed
            | person("claimed_as_dependent_on_another_return", period)
            | person("medicaid_has_known_claiming_tax_unit", period)
        )
