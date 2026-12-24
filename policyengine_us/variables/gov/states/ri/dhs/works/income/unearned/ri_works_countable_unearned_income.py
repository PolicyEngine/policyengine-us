from policyengine_us.model_api import *


class ri_works_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Rhode Island Works countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-10.htm",
        # PDF pages 105-106, 113, 115
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=105",
    )
    defined_for = StateCode.RI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ri.dhs.works.income
        person = spm_unit.members
        excluded_for_ssi = person("ri_works_excluded_for_ssi", period)
        unearned_income = person("tanf_gross_unearned_income", period)
        child_support = person("child_support_received", period)
        # Child support is paid on behalf of a child and can be recorded on the parent.
        gross_unearned = spm_unit.sum(
            where(excluded_for_ssi, child_support, unearned_income)
        )
        child_support_exclusion = min_(
            spm_unit.sum(child_support), p.child_support_disregard
        )
        return max_(gross_unearned - child_support_exclusion, 0)
