from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    ssi_abd_couple,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
    ssi_payment_deferred,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)

from policyengine_us.variables.gov.ssa.ssi.ssi_couple_computation_applies import (
    ssi_facility_separates_spouses,
)


class md_paa_imputed_federal_ssi(Variable):
    value_type = float
    entity = Person
    label = "Maryland PAA imputed federal SSI"
    unit = USD
    definition_period = MONTH
    defined_for = "md_paa_eligible"
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/07.03.07.03",
        "https://regs.maryland.gov/us/md/exec/comar/07.03.07.09",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapXVI-partA-sec1382c.htm",
        "https://www.law.cornell.edu/uscode/text/42/1382#e_1_A",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320400",
    )

    def formula(person, period, parameters):
        # The prospective federal benefit uses the federal countable income,
        # deeming and payment cap. PAA applies its own income budget separately.
        imputed_ssi = person("ssi_if_takes_up", period)
        # The fallbacks start with the applicant's own federal earnings,
        # including the SSI self-employment deduction and student exclusion.
        # A facility also separates spouses without a joint claim.
        separate = (
            person("ssi_claim_is_joint", period.this_year)
            & ssi_facility_separates_spouses(person, period)
        ) | ssi_abd_couple(person, period, separated=True)
        earned = where(
            separate,
            person("ssi_earned_income", period),
            person("ssi_earned_income_after_spousal_loss", period),
        )
        student_exclusion = person(
            "ssi_blind_or_disabled_working_student_exclusion_monthly", period
        )
        unearned = person("ssi_unearned_income", period) + person(
            "ssi_in_kind_support_and_maintenance_monthly", period
        )
        countable_income = _apply_ssi_exclusions_monthly(
            max_(earned - student_exclusion, 0), unearned, parameters, period
        )
        # An SSDI award supplies disability status when the SSI flag is absent.
        ssdi_only = (person("social_security_disability", period) > 0) & ~person(
            "is_ssi_aged_blind_disabled", period.this_year
        )
        imputed_ssi = where(
            ssdi_only,
            max_(person("ssi_amount_if_eligible", period) - countable_income, 0),
            imputed_ssi,
        )
        # SSA cannot pay SSI to people who fail its citizen or
        # qualified-noncitizen test, so there is no federal SSI to impute.
        # PAA then pays allowable needs less net countable income
        # (COMAR 07.03.07.09A).
        immigration_status = person("immigration_status", period.this_year)
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN
        is_qualified_noncitizen = person(
            "is_ssi_qualified_noncitizen", period.this_year
        )
        meets_ssi_immigration_test = is_citizen | is_qualified_noncitizen
        # A person who reports SSI receipt although they fail the model's test
        # (for example one SSA pays under 8 U.S.C. 1612(a)(2)(E), which the
        # model does not encode) gets the SSI SSA pays. Impute the individual
        # rate for the living arrangement less their own federal countable
        # income, and under spouse deeming the lesser of that and
        # the couple rate less own and deemed income (20 CFR 416.1163(d)-(e);
        # POMS SI 01320.430).
        p = parameters(period).gov.ssa.ssi.amount
        arrangement = person("ssi_federal_living_arrangement", period)
        arrangements = SSIFederalLivingArrangement
        in_medical_facility = arrangement == arrangements.MEDICAL_TREATMENT_FACILITY
        # The one-third reduction applies to the Federal benefit rate in use:
        # the individual rate, or the couple rate under spouse deeming
        # (20 CFR 416.1131; POMS SI 01320.400 B.1.e).
        vtr_factor = where(
            arrangement == arrangements.ANOTHER_PERSONS_HOUSEHOLD,
            1 - p.one_third_reduction_rate,
            1,
        )
        individual_rate = where(
            in_medical_facility, p.medical_facility, p.individual * vtr_factor
        )
        individual_ssi = individual_rate - countable_income
        deemed_income = person(
            "ssi_income_deemed_from_ineligible_spouse_monthly", period
        )
        couple_ssi = p.couple * vtr_factor - (countable_income + deemed_income)
        deeming = (
            person("is_ssi_spousal_deeming_applies_monthly", period)
            & ~in_medical_facility
        )
        reported_ssi = max_(
            where(deeming, min_(couple_ssi, individual_ssi), individual_ssi), 0
        )
        reports_ssi = person("receives_ssi", period)
        # COMAR 07.03.07.09. When receipt alone establishes the category,
        # use a supplied payment (including zero) or the prospective rate.
        payment = monthly_input(person, period, "ssi")
        receipt_only = (
            meets_ssi_immigration_test
            & ~person("is_ssi_aged_blind_disabled", period.this_year)
            & ~ssdi_only
            & (reports_ssi | (person("ssi", period) > 0))
        )
        imputed_ssi = where(
            receipt_only, reported_ssi if payment is None else payment, imputed_ssi
        )
        # In the year a person turns 65, SSI based on age starts the month after.
        # Take off the prospective rate until then, so that the wait for SSI
        # doesn't raise the state's payment. Somebody who fails SSI's resource
        # or public institution test has no SSI to wait for.
        waits_for_ssi = (
            (
                ~ssi_age_reached(person, period, parameters)
                | ssi_payment_deferred(person, period, parameters)
            )
            & person("meets_ssi_resource_test", period)
            & ~person("ssi_public_institution_exclusion_applies", period)
        )
        imputed_ssi = where(waits_for_ssi, reported_ssi, imputed_ssi)
        # A qualifying railroad annuity can establish PAA eligibility before
        # the recipient meets SSI's age, blindness, or disability test.
        meets_ssi_category = (
            person("is_ssi_aged_blind_disabled", period.this_year)
            | (person("social_security_disability", period) > 0)
            | (person("ssi", period) > 0)
            | reports_ssi
        )
        return select(
            [meets_ssi_immigration_test & meets_ssi_category, reports_ssi],
            [imputed_ssi, reported_ssi],
            default=0,
        )
