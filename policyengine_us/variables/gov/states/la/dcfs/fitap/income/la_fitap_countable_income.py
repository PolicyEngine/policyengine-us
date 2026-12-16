from policyengine_us.model_api import *


class la_fitap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income"
    unit = USD
    definition_period = MONTH
    # LAC 67:III.1229(A)(27), printed page 19.
    reference = "https://www.doa.la.gov/media/oq1j3hys/67.docx"
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        income = add(
            spm_unit,
            period,
            ["la_fitap_earned_income_after_disregard", "tanf_gross_unearned_income"],
        )
        person = spm_unit.members
        excluded = person("la_fitap_ssi_recipient_excluded", period)
        # Use child support assigned to the person as a proxy for restricted support.
        child_support = add(person, period, ["child_support_received"])
        return income - spm_unit.sum(where(excluded, child_support, 0))
