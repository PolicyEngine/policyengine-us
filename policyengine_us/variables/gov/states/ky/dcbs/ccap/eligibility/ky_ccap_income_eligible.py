from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    family_total,
    protection_marks,
)
from policyengine_us.variables.gov.states.ky.dcbs.ccap.eligibility._limit import (
    cents,
    income_limit,
)
from policyengine_us.variables.gov.usda.snap.income.snap_gross_self_employment_income_person import (
    partnership_profit,
)


def _wages_only(spm_unit, period, parameters, counted):
    person = spm_unit.members
    p = parameters(period).gov.states.ky.dcbs.ccap.income.countable_income
    # Even a cent of interest matters. Deductions cannot cancel other entries.
    other = np.zeros(person.count, dtype=np.float64)
    for source in p.sources:
        if source != "employment_income":
            other += np.abs(person(source, period))
    other += np.abs(person("sstb_self_employment_income", period))
    other += np.abs(partnership_profit(person, period))
    other += np.abs(person("child_support_expense", period))
    return family_total(spm_unit, period, counted * other) == 0


class ky_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/922/002/160/12441/",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/12357/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=7",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=7",
        "https://www.chfs.ky.gov/agencies/dcbs/dcc/Documents/dcc11319.pdf#page=2",
        "https://www.chfs.ky.gov/agencies/dcbs/dcc/Documents/Volume%208%20Child%20Care%20Assistance%20Program.pdf#page=33",
    )

    def formula_2015(spm_unit, period, parameters):
        # 922 KAR 2:160E Section 8(1), effective July 1, 2022, applies the 85% SMI
        # limit by family size at initial application, recertification, and
        # recalculation. The November 2022 ordinary amendment kept that limit.
        # Section 8(3): a child eligible under the Protection and Permanency
        # pathway (Section 5) is eligible without regard to the family's income.
        # P&P status covers a child in foster care or one receiving or needing
        # child protective or preventive services. The waiver applies family-wide
        # because Section 5(1)(a) keys on residing with an applicant who
        # receives or needs the services — every child co-residing with that
        # applicant qualifies, not only the flagged child.
        # The Section 4(5) working-foster-parent income exclusion is covered
        # by the P&P bypass above. The Section 9(6) six-month transition
        # after exceeding the income limit depends on an income change.
        countable_income = spm_unit("ky_ccap_countable_income", period)
        # Section 4(3), renumbered to 4(4) in 2024, excludes all household
        # income for eligibility when the verified worker pathway is funded.
        exclusion_applies = spm_unit(
            "ky_ccap_child_care_worker_exclusion_applies", period
        )
        eligibility_income = where(exclusion_applies, 0, countable_income)
        limit_cents = cents(income_limit(spm_unit, period, parameters))
        if parameters(period).gov.states.ky.dcbs.ccap.income.continuing_fpg_rate:
            # Section 8(6)(b)1.b rounds each person's annual earnings to the
            # nearest dollar before adding them.
            eligibility_income = eligibility_income.astype(np.float64) * MONTHS_IN_YEAR
            direct = reported(spm_unit, "ky_ccap_countable_income", period)
            person = spm_unit.members
            counted = person("ky_ccap_is_caretaker", period) | person(
                "ky_ccap_may_be_caretaker", period
            )
            wages = family_total(
                spm_unit,
                period,
                counted * person("employment_income", period.this_year),
            )
            rounded = family_total(
                spm_unit,
                period,
                counted
                * ((cents(person("employment_income", period.this_year)) + 50) // 100),
            )
            wages_only = _wages_only(spm_unit, period, parameters, counted)
            eligibility_income += where(direct | exclusion_applies, 0, rounded - wages)
            # Allow for float32 drift only on monthly entries or wages alone.
            limit_cents = limit_cents + where(direct | wages_only, 2, 0)
        within_limit = cents(eligibility_income) <= limit_cents
        is_tanf = spm_unit("is_tanf_enrolled", period)
        person = spm_unit.members
        marked = protection_marks(person, period)
        if (period.start.year, period.start.month) < (2019, 6):
            is_protection_permanency = spm_unit.any(marked)
        else:
            is_protection_permanency = family_total(spm_unit, period, marked) > 0
        return is_tanf | is_protection_permanency | within_limit
