from policyengine_us.model_api import *


def outside_state_school_meals(person, period, parameters):
    """Identify pupils excluded from public-school-only universal programs."""
    p = parameters(period).gov.usda.school_meals
    state = person.household("state_code_str", period)
    return (
        person("is_in_k12_school", period)
        & person("is_in_k12_nonpublic_school", period)
        & is_in(state, p.states_with_free_meals_in_public_schools_only)
    )


def only_nonpublic_pupils(spm_unit, period):
    """Whether the family has K-12 pupils and all are in nonpublic schools."""
    person = spm_unit.members
    pupil = person("is_in_k12_school", period)
    nonpublic = person("is_in_k12_nonpublic_school", period)
    return spm_unit.any(pupil) & ~spm_unit.any(pupil & ~nonpublic)


class state_has_universal_free_school_meals(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "State has universal free school meals"
    documentation = (
        "Whether the SPM unit lives in a state that offers free breakfast "
        "and lunch to all students regardless of household income. "
        "When is_in_k12_nonpublic_school is true for every K-12 pupil in "
        "the unit, the public school restriction excludes both meals in "
        "California and Colorado and breakfast in Arkansas, Delaware and "
        "South Carolina."
    )
    reference = (
        "https://frac.org/hsmfa-report-2024",
        # PDF pages 2-3
        "https://aedn.assembly.ca.gov/sites/aedn.assembly.ca.gov/files/AB%201178%20%28Luz%20Rivas%29.pdf#page=2",
        "https://leg.colorado.gov/bills/hb22-1414",
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2025R%2FPublic%2FACT123.pdf#page=2",
        "https://legis.delaware.gov/SessionLaws/Chapter/GetPdfDocument?fileAttachmentId=650776#page=1",
        "https://www.scstatehouse.gov/sess126_2025-2026/appropriations2026/tap1b.htm#s1",
    )

    def formula(spm_unit, period, parameters):
        state = spm_unit.household("state_code_str", period)
        p = parameters(period).gov.usda.school_meals
        offered = p.state_universal_free_meals[state].astype(bool)
        public_only = is_in(state, p.states_with_free_meals_in_public_schools_only)
        return offered & ~(public_only & only_nonpublic_pupils(spm_unit, period))
