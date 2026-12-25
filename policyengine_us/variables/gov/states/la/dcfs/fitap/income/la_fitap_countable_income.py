from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class la_fitap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
        "https://public.powerdms.com/LADCFS/documents/398911#page=2",
    )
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
        # B-620-23 counts loan interest even when account interest is excluded.
        if "interest_income" in excluded:
            person = spm_unit.members
            loan = person("la_fitap_loan_interest_income", period.this_year)
            interest = person("interest_income", period.this_year)
            unearned = (
                unearned
                + spm_unit.sum(np.clip(loan, 0, max_(interest, 0))) / MONTHS_IN_YEAR
            )
        earned = add(spm_unit, period, ["la_fitap_earned_income_after_disregard"])
        # B-651-4 screens applicants before the time-limited deduction.
        standard = p.states.la.dcfs.fitap.income.deductions.standard
        wages = spm_unit.members("tanf_gross_earned_income", period)
        initial_income = spm_unit.sum(max_(wages - standard, 0)) + unearned
        enrolled = spm_unit("is_tanf_enrolled", period)
        passes_screen = initial_income < spm_unit("la_fitap_flat_grant", period)
        return where(enrolled | passes_screen, earned + unearned, initial_income)
