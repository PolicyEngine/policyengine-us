from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca._relief_cases import (
    case_ceiling,
    monthly_cash,
    studies_full_time,
)
from policyengine_us.variables.gov.local.ca.ala.ga._case import (
    case_total,
    spouse_in_case,
)
from policyengine_us.variables.gov.local.ca.sf.caap.eligibility.ca_sf_caap_eligible_person import (
    receives_ssi_or_capi,
)


def claimants(person, period):
    eligible = person("ca_sf_caap_eligible_person", period)
    return eligible & ~studies_full_time(person, period)


def pays_cases_apart(spm_unit, period):
    """Pay multiple cases separately when no in-kind aid needs allocating."""
    person = spm_unit.members
    claims = claimants(person, period)
    spouse = spouse_in_case(person, period)
    # Spouses share the first spouse's row as their case ID. Only
    # claimants enter the comparison, even when just one spouse claims.
    row = np.arange(person.count)
    case_id = where(spouse >= 0, min_(row, spouse), row)
    first = spm_unit.min(where(claims, case_id, np.inf))
    last = spm_unit.max(where(claims, case_id, -1))
    # Household inputs cannot identify which case received the help.
    in_kind = spm_unit("ca_sf_caap_income_in_kind", period)
    return (first < last) & (in_kind == 0)


class ca_sf_caap_separate_cases(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "San Francisco County CAAP grants for separate cases"
    definition_period = MONTH
    defined_for = "in_san_francisco"
    reference = (
        "https://www.sfhsa.org/sites/default/files/media/document/2026-10/manual_caap_eligibility_10_5_2026_.pdf#page=56",
        "https://www.sfhsa.org/sites/default/files/media/document/2026-10/manual_caap_eligibility_10_5_2026_.pdf#page=219",
    )

    def formula_2025(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = person("ca_sf_caap_eligible_person", period)
        claims = claimants(person, period)
        p = parameters(period).gov.local.ca.sf.caap
        sources = p.countable_income.sources
        earned = monthly_cash(person, period, sources.earned)
        recipient = person.spm_unit("ca_sf_caap_is_recipient", period.this_year)
        disregard = where(recipient, p.earned_income_disregard.calc(earned), 0)
        income = (
            max_(earned - disregard, 0)
            + monthly_cash(person, period, sources.unearned)
            + monthly_cash(person, period, sources.other)
        )
        participating = eligible & person("is_in_work_program", period)
        # Keep the shared ceiling for homes receiving assistance in kind.
        paes = where(
            person.spm_unit("ca_sf_caap_income_in_kind", period) > 0,
            spm_unit.project(spm_unit.any(participating)),
            case_total(person, period, participating) > 0,
        )
        ga_table = p.amount.ga.by_family_size
        paes_table = p.amount.paes.by_family_size
        single = where(paes, paes_table["1"], ga_table["1"])
        couple = where(paes, paes_table["2"], ga_table["2"])
        # An unaided spouse retains half the two-person standard.
        available = where(
            receives_ssi_or_capi(person, period), 0, max_(income - couple / 2, 0)
        )
        return case_ceiling(person, period, claims, income, single, couple, available)
