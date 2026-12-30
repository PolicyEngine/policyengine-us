from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    ssi_state_supplement,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class pa_ssp(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania State Supplementary Payment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.1.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.21.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.36.html",
        # POMS SI 01415.058 K.1-K.2
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#k",
        # POMS SI PHI01415.010 Appendix I, Chart 35, note 2
        "https://secure.ssa.gov/poms.nsf/lnx/0501415010PHI",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ma/387_SSI/387_Appendix_A.htm",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ltc/450_Income/450_2_Countable_Income.htm#450.243_SSI_Benefits",
    )
    documentation = (
        "Operations Memorandum 24-10-02 applies the new Medicaid facility "
        "amount to ongoing months from January 2025 and earlier months "
        "authorized retroactively for A/J/M 45 after December 23, 2024."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dhs.ssp
        arrangement = person("pa_ssp_living_arrangement", period)
        arrangements = arrangement.possible_values
        personal_care = arrangement == arrangements.PERSONAL_CARE
        care = (arrangement == arrangements.DOMICILIARY_CARE) | personal_care
        # In the household of another, income reduces the supplement only above
        # the one-third-reduced FBR that the helper uses (662.67 in 2026; MA
        # Handbook 387 Appendix A: $688.20 = 662.67 + 25.53).
        individual = p.amount.individual[arrangement]
        couple = p.amount.couple[arrangement]

        joint = person("ssi_couple_computation_applies", period)
        spouse = _ssi_spouse_index(person, period.this_year)
        spouse_row = max_(spouse, 0)
        personal_care_couple = (
            joint & (spouse >= 0) & (personal_care | personal_care[spouse_row])
        )
        # Only the move month uses the joint computation in personal care.
        # Pay each spouse half their own arrangement's couple rate.
        payment = ssi_state_supplement(
            person,
            period,
            parameters,
            where(personal_care_couple, couple / 2, individual),
            couple,
            federal_payment_rules=care,
            joint=joint & ~personal_care_couple,
        )
        # Compare at the income array's precision so the exact combined
        # SSI and SSP cutoff yields zero after separation (20 CFR 416.2025(b)(4)).
        separated = person("pa_ssp_personal_care_separation", period)
        countable = person("ssi_countable_income_monthly", period)
        federal = person("ssi_amount_if_eligible", period)
        combined_limit = (federal + individual).astype(countable.dtype)
        payment = where(separated & (countable >= combined_limit), 0, payment)
        age = person("age", period.this_year)
        payment = where(care & (age < p.care_age_threshold), 0, payment)
        # LTC Handbook 450.243: SSI recipients in a Medicaid facility get the
        # state-issued Supplement for Personal Needs, so federal rounding and
        # the federal minimum payment do not apply.
        medical = arrangement == arrangements.MEDICAID_INSTITUTION
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        if period.start.year < 2025:
            retroactive = person("pa_ssp_retroactive_authorization", period)
            if np.any(retroactive):
                # The memo applies the January 2025 rate to those months.
                rates = parameters("2025-01-01").gov.states.pa.dhs.ssp.amount
                individual = where(
                    retroactive, rates.individual.MEDICAID_INSTITUTION, individual
                )
        return where(medical, receives_ssi * individual, payment)
