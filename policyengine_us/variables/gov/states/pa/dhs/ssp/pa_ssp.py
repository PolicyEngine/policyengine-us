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
        previous_care = person("pa_ssp_care_home", period.last_month)
        previous_personal_care = (
            previous_care == previous_care.possible_values.PERSONAL_CARE
        )
        move_month = personal_care_couple & ~(
            previous_personal_care | previous_personal_care[spouse_row]
        )

        # Set each spouse's standard directly for personal care home couples.
        # Use half their own arrangement's couple rate for the move month and
        # the individual rate for later months.
        payment = ssi_state_supplement(
            person,
            period,
            parameters,
            where(move_month, couple / 2, individual),
            couple,
            federal_payment_rules=care,
            joint=joint & ~personal_care_couple,
        )
        age = person("age", period.this_year)
        payment = where(care & (age < p.care_age_threshold), 0, payment)
        # LTC Handbook 450.243: SSI recipients in a Medicaid facility get the
        # state-issued Supplement for Personal Needs, so federal rounding and
        # the federal minimum payment do not apply.
        medical = arrangement == arrangements.MEDICAID_INSTITUTION
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        return where(medical, receives_ssi * individual, payment)
