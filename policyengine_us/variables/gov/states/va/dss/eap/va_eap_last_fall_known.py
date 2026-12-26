from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.eap.va_eap_disabled import (
    va_eap_disability_test,
    va_eap_disability_without_ssi,
    va_eap_october,
    va_eap_ssi,
)


class va_eap_last_fall_known(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Last fall's SSI and income are known for Virginia EAP fuel assistance"
    documentation = "Virginia takes fuel assistance applications in October and November before the benefit year and counts the income of the month before the application. True if SSI is entered for last September, October and November, a member received it, each member's amount was the same in all three months, and the entries show the other income of that fall. Other income is entered by the year, so a recipient's SSI must be the amount that the model works out from last year's entries, and nobody else may have other income in either year. It also takes last year's ages and disabilities and, with a child, Medicare or an auxiliary grant, last year's state. TANF, Medicare premiums, a member who turns 18 or 60, or SSI that another member started since leave last fall unknown. Then October of the benefit year and the benefit year's income stand in."
    reference = (
        # PDF pages 14, 37-38
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=37",
        # Fuel assistance for federal fiscal year 2026: applications from
        # October 14 to November 14, 2025.
        "https://liheapch.acf.gov/docs/2026/state-plans/VA_Plan_2026.pdf#page=4",
    )
    defined_for = StateCode.VA

    def formula(spm_unit, period, parameters):
        last_year = period.last_year
        october = va_eap_october(last_year)
        last_fall = [october.offset(n) for n in (-1, 0, 1)]
        if not all(
            has_input_for_period(spm_unit.simulation, "ssi", month)
            for month in last_fall
        ):
            return spm_unit.filled_array(False)

        p = parameters(period).gov.states.va
        person = spm_unit.members
        ssi = person("ssi", october)
        receives = ssi > 0

        # Income other than SSI is entered by the year. A job that began or
        # ended during last year makes a twelfth of the year differ from the
        # month before the application.
        sources = p.dss.eap.income.sources
        other_sources = [
            source for source in (*sources.earned, *sources.unearned) if source != "ssi"
        ]

        def has_other_income(year):
            return np.any([person(name, year) > 0 for name in other_sources], axis=0)

        had_other_income = has_other_income(last_year)
        # SSI falls as countable income rises, so the amount entered shows a
        # recipient's income of the month. SSI at the full rate shows only
        # that the income was within the SSI exclusions.
        as_calculated = np.abs(ssi - person("ssi_if_takes_up", october)) < 0.02
        reduced = person("ssi_countable_income_monthly", october) > 0
        income_known = where(
            receives,
            as_calculated & (reduced | ~had_other_income),
            ~had_other_income & ~has_other_income(period),
        )

        age = person("age", period)
        age_last_year = person("age", last_year)
        elderly = age >= p.dss.eap.age.elderly
        disabled = va_eap_disability_test(person, october)

        def turns(limit):
            return (age >= limit) & (age - 1 < limit)

        in_doubt = (
            ~income_known
            # SSI that started since, or an entry for last fall left out.
            | (~receives & va_eap_ssi(person, va_eap_october(period)))
            | (~receives & (person("ssi", period) > 0))
            # Last year's age or disability left out. Before 65, SSI is only
            # for blind or disabled people.
            | (np.abs(age - age_last_year) > 1)
            | (
                (receives | va_eap_disability_without_ssi(person, period))
                & ~disabled
                & ~elderly
            )
            | turns(p.dss.eap.age.elderly)
            | turns(p.dss.eap.income.child_earnings_age_limit)
        )
        for month in last_fall:
            in_doubt = (
                in_doubt
                | (np.abs(person("ssi", month) - ssi) >= 0.01)
                | (va_eap_ssi(person, month) != receives)
            )

        # TANF and Medicare premiums must be zero in both years. Last year's
        # state decides them. Without an entry it reads as another state.
        other_amounts = ["tanf", "medicare_part_a_premium", "medicare_part_b_premium"]
        no_other_amounts = (add(spm_unit, last_year, other_amounts) == 0) & (
            add(spm_unit, period, other_amounts) == 0
        )
        needs_state = (
            (age_last_year < p.dss.tanf.eligibility.age_limit.student)
            | person("va_ag_certified", october)
            | person("is_medicare_eligible", last_year)
        )
        in_virginia = spm_unit.household("state_code_str", last_year) == "VA"
        return (
            spm_unit.any(receives)
            & ~spm_unit.any(in_doubt)
            & no_other_amounts
            & (in_virginia | ~spm_unit.any(needs_state))
        )
