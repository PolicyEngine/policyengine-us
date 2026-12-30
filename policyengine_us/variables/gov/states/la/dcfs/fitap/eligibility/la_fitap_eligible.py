from policyengine_us.model_api import *


class la_fitap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana FITAP eligible"
    documentation = (
        "Without current_pregnancy_month, pregnancy alone cannot qualify the family."
    )
    definition_period = MONTH
    reference = (
        "https://www.legis.la.gov/legis/Law.aspx?d=100599",
        "https://public.powerdms.com/LADCFS/documents/400544",
        # Printed pages 17 and 19–20.
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        return _is_fitap_eligible(spm_unit, period, demographic_eligible)

    def formula_1997_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov
        age = person("age", period.this_year)
        is_student = person("is_in_secondary_school", period)
        age_limit = p.hhs.tanf.cash.eligibility.age_limit
        # LAC 67:III.1221(A) covers children under 18 and 18-year-old students.
        included = ~person("la_fitap_ssi_recipient_excluded", period)
        child_eligible = included & (
            age < where(is_student, age_limit.student, age_limit.non_student)
        )

        minimum_month = p.states.la.dcfs.fitap.eligibility.minimum_pregnancy_month
        pregnancy_eligible = (
            person("is_pregnant", period)
            & (person("current_pregnancy_month", period) >= minimum_month)
            & included
        )
        demographic_eligible = spm_unit.any(child_eligible | pregnancy_eligible)
        return _is_fitap_eligible(spm_unit, period, demographic_eligible)


def _is_fitap_eligible(spm_unit, period, demographic_eligible):
    # Per LAC 67:III.1223: Must be US citizen or qualified alien
    immigration_eligible = (
        add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
    )

    # Per LAC 67:III.1229: Countable income <= flat grant
    income_eligible = spm_unit("la_fitap_income_eligible", period)

    return demographic_eligible & immigration_eligible & income_eligible
