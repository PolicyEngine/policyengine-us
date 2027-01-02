from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._newest_entry import newest_entry


class la_fitap_flat_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP flat grant"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.doa.la.gov/media/owxdvnsb/0002.pdf#page=174",
        # Printed pages 15 and 19–20.
        "https://www.doa.la.gov/media/oq1j3hys/67.docx",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-67-SS-III-1223",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-67-SS-III-1229",
        "https://public.powerdms.com/LADCFS/documents/398424",
    )
    defined_for = StateCode.LA

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        person = spm_unit.members
        left_out = person("la_fitap_ssi_recipient_excluded", period) | person(
            "la_fitap_outside_filing_unit", period
        )
        # Section 1229(G) counts a disqualified parent's income but not needs.
        # Manual C-120-FITAP, in force since October 1, 2017. The model follows
        # this page from January 2018, as la_fitap_outside_filing_unit does.
        if period.start.year >= 2018:
            lawful = person("is_citizen_or_legal_immigrant", period.this_year)
            left_out = left_out | ~lawful
            # Sections 1203, 1223 and 1229. A child excluded for status
            # cannot qualify the adults. Preserve C-122 for SSI-only homes
            # and the separate pregnancy route under section 1221.
            p = parameters(period).gov
            limit = p.hhs.tanf.cash.eligibility.age_limit
            student = person("is_in_secondary_school", period)
            child = person("age", period.this_year) < where(
                student, limit.student, limit.non_student
            )
            if np.any(child & ~lawful):
                kcsp = newest_entry(
                    person, "la_fitap_receives_kinship_care_subsidy", period
                )
                minimum = p.states.la.dcfs.fitap.eligibility.minimum_pregnancy_month
                pregnant = person("is_pregnant", period) & (
                    person("current_pregnancy_month", period) >= minimum
                )
                qualifies = ~left_out & ((child & ~kcsp) | pregnant)
                no_case = spm_unit.any(child & ~lawful) & ~spm_unit.any(qualifies)
                size = where(no_case, 0, size)
        filing_unit_size = size - spm_unit.sum(left_out).astype(int)
        # The flat grant table starts at one member.
        grant = _flat_grant_for_size(max_(filing_unit_size, 1), period, parameters)
        return where(filing_unit_size > 0, grant, 0)


def _flat_grant_for_size(size, period, parameters):
    p = parameters(period).gov.states.la.dcfs.fitap.flat_grant

    # For size > max_table_size: grant[max] + grant[excess] - adjustment
    is_over_max = size > p.max_table_size

    # Base amount (capped at max_table_size)
    capped_size = min_(size, p.max_table_size)
    base_amount = p.amount[capped_size]

    # Excess calculation for size > max_table_size
    excess_size = max_(size - p.max_table_size, 1)
    capped_excess_size = min_(excess_size, p.max_table_size)
    excess_amount = p.amount[capped_excess_size]

    return where(
        is_over_max,
        base_amount + excess_amount - p.excess_adjustment,
        base_amount,
    )
