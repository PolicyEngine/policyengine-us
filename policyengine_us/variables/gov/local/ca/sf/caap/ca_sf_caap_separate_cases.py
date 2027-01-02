from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca._relief_cases import (
    case_ceiling,
    monthly_cash,
    studies_full_time,
)
from policyengine_us.variables.gov.local.ca.sf.caap.eligibility.ca_sf_caap_eligible_person import (
    receives_ssi_or_capi,
)


class ca_sf_caap_separate_cases(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "San Francisco County CAAP ceiling for separate cases"
    definition_period = MONTH
    defined_for = "in_san_francisco"
    reference = (
        "https://www.sfhsa.org/sites/default/files/media/document/2026-10/manual_caap_eligibility_10_5_2026_.pdf#page=56",
        "https://www.sfhsa.org/sites/default/files/media/document/2026-10/manual_caap_eligibility_10_5_2026_.pdf#page=219",
    )

    def formula_2025(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = person("ca_sf_caap_eligible_person", period)
        claims = eligible & ~studies_full_time(person, period)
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
        paes = spm_unit.project(
            spm_unit.any(eligible & person("is_in_work_program", period))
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
