from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)


class ne_child_care_subsidy_in_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Has a provider and attends care under Nebraska Child Care Subsidy"
    documentation = (
        "False for a person with no provider and for one reported at zero "
        "attendance days. A person whose days are left out counts as attending."
    )
    defined_for = StateCode.NE
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=23"

    def formula(person, period, parameters):
        provider = person("ne_child_care_subsidy_provider_type", period)
        # 392 NAC 3-004.01(A) pays "by attendance, not enrollment", whatever the
        # provider's type. Days left out are -0.0 and may mean any schedule.
        days = person("childcare_attending_days_per_month", period.this_year)
        attends = (days > 0) | np.signbit(days)
        return (provider != NEChildCareSubsidyProviderType.NONE) & attends
