from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.sf.caap.ca_sf_caap_separate_cases import (
    pays_cases_apart,
)


class ca_sf_caap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for San Francisco County CAAP due to income"
    definition_period = MONTH
    defined_for = "in_san_francisco"
    reference = (
        "https://www.sfhsa.org/sites/default/files/media/document/2026-10/manual_caap_eligibility_10_5_2026_.pdf#page=155",
    )

    def formula(spm_unit, period, parameters):
        # We don't track the applicant-vs-recipient gross/net income-test split
        # at the moment; net income below the max grant is applied uniformly
        # (SEC. 20.7-10).
        countable_income = spm_unit("ca_sf_caap_countable_income", period)
        max_grant = spm_unit("ca_sf_caap_max_grant", period)
        eligible = countable_income < max_grant
        if period.start.year >= 2025:
            separate = spm_unit("ca_sf_caap_separate_cases", period)
            eligible = where(pays_cases_apart(spm_unit, period), separate > 0, eligible)
        return eligible
