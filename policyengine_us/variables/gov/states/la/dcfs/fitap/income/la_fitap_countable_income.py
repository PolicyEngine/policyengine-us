from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class la_fitap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.doa.la.gov/media/oq1j3hys/67.docx"
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        excluded = p.states.la.dcfs.fitap.income.excluded_unearned_sources
        gross = "tanf_gross_unearned_income"
        if has_input_for_period(spm_unit.simulation, gross, period):
            # A supplied total already includes the excluded sources.
            unearned = max_(
                add(spm_unit, period, [gross]) - add(spm_unit, period, excluded), 0
            )
        else:
            # Exclude before summing so interest cannot round down the grant.
            sources = p.hhs.tanf.cash.income.sources.unearned
            unearned = add(
                spm_unit, period, [name for name in sources if name not in excluded]
            )
        earned = add(spm_unit, period, ["la_fitap_earned_income_after_disregard"])
        return earned + unearned
