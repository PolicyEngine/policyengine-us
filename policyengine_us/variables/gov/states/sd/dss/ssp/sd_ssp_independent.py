from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)


class sd_ssp_independent(Variable):
    value_type = float
    entity = Person
    label = "South Dakota independent living state supplement"
    definition_period = MONTH
    unit = USD
    reference = "https://sdlegislature.gov/Rules/Administrative/67:12:14"
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dss.ssp
        # The gross sources keep interest and dividends, which SSI's own list
        # leaves out (20 CFR 416.1124(c)(22)).
        earned_sources = parameters(period).gov.ssa.ssi.income.sources.earned
        unearned_sources = ssi_gross_unearned_sources(parameters, period)
        floored_sources = [
            max_(person(name, period), 0)
            for name in list(earned_sources) + unearned_sources
        ]
        own_income = sum(floored_sources)
        receives_ssi = (person("ssi_before_combined_limit", period) > 0) | person(
            "receives_ssi", period
        )
        arrangement = person("ssi_state_supplement_living_arrangement", period)
        la = arrangement.possible_values
        independent = (arrangement == la.OWN_HOUSEHOLD) | (
            arrangement == la.ANOTHER_PERSONS_HOUSEHOLD
        )
        student = person("is_full_time_student", period.this_year) | person(
            "is_part_time_college_student", period.this_year
        )
        setting = person("sd_ssp_care_setting", period)
        in_care = (
            (setting != setting.possible_values.NONE)
            | person("sd_ssp_care_certified", period)
            | person("ssi_lives_in_medical_treatment_facility", period)
        )
        qualifies = (
            receives_ssi
            & independent
            & (person("age", period.this_year) >= p.minimum_age)
            & ~student
            # ARSD 67:12:14:02(4) and POMS DEN01415.011 B: institutionalized,
            # assisted living and adult foster care residents are not eligible.
            & ~in_care
        )
        # NOTE: ARSD 67:12:14 and POMS DEN01415.011 B.5 are silent on a
        # married recipient whose spouse does not qualify; that recipient is
        # treated as an individual, with no spousal income pooling.
        # NOTE: the couple split requires ssi_claim_is_joint, so a couple
        # whose SSI receipt is given only by receives_ssi needs both spouses'
        # aged, blind or disabled inputs to be paid as a couple.
        # NOTE: an eligible couple's other income is pooled. POMS SI DEN01415.011
        # B.5.b pays "individuals and couples ... who have no other income";
        # ARSD 67:12:14:03(2) reads per person ("The person is receiving other
        # income").
        couple = person("ssi_claim_is_joint", period.this_year) & (
            _ssi_couple_total(person, period.this_year, qualifies.astype(int)) > 1
        )
        other_income = where(
            couple, _ssi_couple_total(person, period.this_year, own_income), own_income
        )
        spouse = _ssi_spouse_index(person, period.this_year)
        position = person.marital_unit.reference_entity.members_position
        first = position < position[np.maximum(spouse, 0)]
        amount = where(
            couple,
            where(first, p.couple_first_amount, p.couple_second_amount),
            p.individual_amount,
        )
        return (qualifies & (other_income == 0)) * amount
