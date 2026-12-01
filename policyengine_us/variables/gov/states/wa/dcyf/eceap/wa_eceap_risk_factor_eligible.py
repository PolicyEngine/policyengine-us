from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_income_eligible import (
    eceap_income_and_basis,
)


class wa_eceap_risk_factor_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Risk-factor eligible for Washington ECEAP"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.512",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        # The risk-factor pathway (RCW 43.216.512) expires 2030-08-01, when
        # the standard threshold rises to 50% SMI and the pathway becomes
        # redundant.
        if not p.income.risk_factor_pathway.in_effect:
            return False

        income, basis = eceap_income_and_basis(person, period, parameters, p)
        # The risk-factor band starts above the standard income limit.
        if p.uses_fpg:
            lower_rate = p.income.fpg_rate
            upper_rate = p.income.risk_factor_pathway.fpg_rate
        else:
            lower_rate = p.income.smi_rate
            upper_rate = p.income.risk_factor_pathway.smi_rate
        lower_bound = np.round(basis * lower_rate, 2)
        upper_bound = np.round(basis * upper_rate, 2)
        income = np.round(income, 2)
        in_income_band = (income > lower_bound) & (income <= upper_bound)

        # Modelable risk factors from RCW 43.216.512 and DCYF priority points.
        # Unmodeled risk factors at the moment: domestic violence, incarcerated
        # parent of this child, teen parent, parent education level, substance
        # abuse, premature birth or low birth weight, chronic health condition,
        # deployed military parent, loss of caregiver, Indian Boarding School
        # family history, English-language-learner status (we track non-English-
        # speaking home at the household level, but not per-person English
        # proficiency reliably).
        year = period.this_year
        esl = person.household("is_non_english_speaking_home", year)
        migrant = person("is_migratory_child", year)
        developmental_delay = person("has_developmental_delay", year)
        has_iep = person("has_individualized_education_program", year)
        child_welfare_involvement = person("is_in_foster_care", period) | person(
            "was_in_foster_care", year
        )
        # is_single_parent_household is only True on the unmarried tax-unit
        # head; project from the parent to the child via the SPM unit.
        single_parent_in_unit = person.spm_unit.any(
            person("is_single_parent_household", year)
        )
        has_risk_factor = (
            esl
            | migrant
            | developmental_delay
            | has_iep
            | child_welfare_involvement
            | single_parent_in_unit
        )

        return in_income_band & has_risk_factor
