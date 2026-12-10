from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


class tx_ssi_state_supplement_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Texas SSI State Supplement eligible"
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-358-381",
        "https://statutes.capitol.texas.gov/Docs/HR/htm/HR.32.htm",
        "https://www.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/h-6000-co-payment-ssi-cases",
        "https://www.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/h-1500-personal-needs-allowance",
        "https://www.ecfr.gov/current/title-20/section-416.1163#p-416.1163(f)(5)",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-B/section-416.212#p-416.212(b)(1)",
        "https://secure.ssa.gov/poms.nsf/lnx/0500520140",
        "https://www.govinfo.gov/content/pkg/STATUTE-101/pdf/STATUTE-101-Pg1330.pdf#page=306",
    )

    def formula(person, period, parameters):
        # 1 TAC 358.381(c)(2): "For a person receiving the reduced SSI federal
        # benefit rate, HHSC issues a supplement to give the person a PNA at
        # the minimum level set by the HHSC executive commissioner." The
        # reduced standard is SSI's medical treatment facility rate (20 CFR
        # 416.414).
        arrangement = person("ssi_federal_living_arrangement", period)
        has_facility_arrangement = (
            arrangement == SSIFederalLivingArrangement.MEDICAL_TREATMENT_FACILITY
        )
        # H-6000: the resident "remains eligible for SSI if their countable
        # income does not exceed the SSI reduced standard payment amount", so
        # countable income equal to it, with a $0 federal payment, still
        # qualifies. 20 CFR 416.1163(f)(5): while the $30 rate applies, an
        # ineligible spouse's income is not deemed and only the resident's own
        # countable income counts. For a couple both in a facility, SSI's
        # couple computation gives each spouse half the couple's countable
        # income, held to their $30 half of the $60 couple standard (H-6000).
        p = parameters(period).gov.ssa.ssi
        own_countable_income = max_(
            person("ssi_countable_income_monthly", period)
            - person("ssi_income_deemed_from_ineligible_spouse_monthly", period),
            0,
        )
        within_reduced_rate = own_countable_income <= p.amount.medical_facility
        eligible_for_ssi = (
            person("is_ssi_eligible", period)
            & person("takes_up_ssi_if_eligible", period.this_year)
            & within_reduced_rate
            # abolish_ssi is a scalar Python bool, so negate it with `not`;
            # `~` on a bool is integer inversion (~True == -2).
            & (not p.abolish_ssi)
        )
        receives_ssi = person("receives_ssi", period)
        in_facility = person("is_in_medicaid_facility", period)
        return (
            (eligible_for_ssi | receives_ssi) & has_facility_arrangement & in_facility
        )

    def formula_1988_07_01(person, period, parameters):
        eligible = tx_ssi_state_supplement_eligible.formula(person, period, parameters)
        # Countable income can bring a continued community-rate payment down
        # to the same amount as an ordinary facility payment.
        temporary_institutionalization = person(
            "ssi_temporary_institutionalization_applies", period
        )
        # A payment above the facility rate also rules out the supplement.
        facility_rate = parameters(period).gov.ssa.ssi.amount.medical_facility
        return (
            eligible
            & ~temporary_institutionalization
            & (person("ssi", period) <= facility_rate)
        )
