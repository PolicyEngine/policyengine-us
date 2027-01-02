from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_in_kind_support_and_maintenance_monthly import (
    individual_ism,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    ssi_abd_couple,
)
from policyengine_us.variables.gov.states.ca.cdss.capi._ca_capi_ssi_ssp_standard import (
    ca_capi_couple_computation,
    ca_capi_income_budgets,
    ca_capi_spouse_ssi_ssp,
    ca_capi_ssi_ssp_standard,
)
from policyengine_us.variables.gov.states.ca.cdss.state_supplement._ca_state_supplement_rates import (
    ca_in_title_xix_facility,
)


class ca_capi_person(Variable):
    value_type = float
    entity = Person
    label = "California CAPI amount per person"
    unit = USD
    definition_period = MONTH
    defined_for = "ca_capi_eligible_person"
    reference = (
        # PDF pages 3-4,25,30,47
        "https://www.cdss.ca.gov/Portals/9/CAPI/CAPI_Regulations-Accessible.pdf#page=3",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=18940",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=18941",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
        "https://www.law.cornell.edu/cfr/text/20/416.1160",
    )

    def formula(person, period, parameters):
        # California-only placement separates even spouses without a joint
        # SSI claim. Count each spouse's own income (20 CFR 416.414(b)(3)).
        # NOTE: this own income still leaves out the student earned income exclusion.
        joint = ca_capi_couple_computation(person, period)
        separated = ssi_abd_couple(person, period) & ~joint
        medical_facility = ca_in_title_xix_facility(person, period)
        countable_income = person("ca_capi_countable_income", period)
        if np.any(separated):
            # 20 CFR 416.1140: only the spouse at home counts their own
            # support for this income month, before the general exclusion.
            support = where(
                medical_facility, 0, individual_ism(person, period, parameters)
            )
            own_alone = _apply_ssi_exclusions_monthly(
                person("ssi_earned_income", period.this_year) / MONTHS_IN_YEAR,
                person("ssi_unearned_income", period.this_year) / MONTHS_IN_YEAR
                + support,
                parameters,
                period,
            )
            countable_income = where(separated, own_alone, countable_income)
        payment_standard = person("ca_capi_payment_standard", period)
        deemed_income = person(
            "ssi_income_deemed_from_ineligible_spouse_monthly", period
        )
        own_income = max_(countable_income - where(separated, 0, deemed_income), 0)
        # Deeming needs an ineligible spouse living in the same household
        # (20 CFR 416.1160(a)(1)), so a Title XIX facility resident counts
        # only their own income.
        income = where(medical_facility, own_income, countable_income)
        # NOTE: the reduced-needs standards for another person's household are
        # not modeled (issue 7892), so those recipients get the
        # independent-living standard.
        benefit = max_(payment_standard - income, 0)

        # Mixed couple: the spouse's SSI/SSP counts as unearned income based on
        # need (MPP 49-035.221), subtracted with the couple's countable income
        # from the couple standard (MPP 49-055.32).
        capi_eligible = person("ca_capi_eligible_person", period.this_year)
        couple_with_spouse = joint & ~(
            _ssi_couple_total(person, period.this_year, capi_eligible.astype(int)) > 1
        )
        spouse_ssi_ssp = ca_capi_spouse_ssi_ssp(person, period)
        couple_income = _ssi_couple_total(person, period.this_year, countable_income)
        # A spouse counts as an eligible spouse only while receiving SSI/SSP
        # (MPP 49-005(e)(3), 49-050.13). A spouse paid neither is an
        # ineligible spouse (MPP 49-005(i)(2)), whose income is deemed.
        spouse_paid = spouse_ssi_ssp > 0
        mixed = couple_with_spouse & spouse_paid
        unpaid_spouse = couple_with_spouse & ~spouse_paid
        mixed_benefit = max_(payment_standard - couple_income - spouse_ssi_ssp, 0)
        # Stored standards and payments use float32; couple income uses
        # float64. Normalize cancellation within the stored standard's
        # precision so an exhausted benefit cannot create income eligibility.
        exhausted = np.isclose(
            payment_standard,
            couple_income + spouse_ssi_ssp,
            rtol=np.finfo(payment_standard.dtype).eps,
            atol=0,
        )
        mixed_benefit = where(exhausted, 0, mixed_benefit)

        # MPP 49-035.71 follows the SSI spouse-to-spouse deeming steps: the
        # federal and state parts are each the lesser of the individual and the
        # deeming computation (POMS SI 01320.430 D; WIC 18940(b), 18941). The
        # 1999 CAPI form SOC 452 takes the lesser of the two totals instead.
        # NOTE: the federal parts use the independent-living benefit rates.
        individual_standard, couple_standard = ca_capi_ssi_ssp_standard(
            person, period, parameters
        )
        fbr = parameters(period).gov.ssa.ssi.amount
        individual_federal = fbr.individual - own_income
        # The unpaid spouse contributes to the combined budget only.
        own_alone, _ = ca_capi_income_budgets(
            person,
            period,
            parameters,
            person("ssi_in_kind_support_and_maintenance_monthly", period),
        )
        individual_federal = where(
            unpaid_spouse, fbr.individual - own_alone, individual_federal
        )
        deeming_income = where(unpaid_spouse, couple_income, countable_income)
        couple_federal = fbr.couple - deeming_income
        federal = max_(min_(individual_federal, couple_federal), 0)
        individual_supplement = individual_standard - fbr.individual
        # NOTE: a guard (POMS SI 01320.430 C.4.c); the couple state part exceeds
        # the individual part in every modeled year.
        couple_supplement = max_(couple_standard - fbr.couple, individual_supplement)
        # Income above a federal rate reduces the matching state supplement.
        supplement = min_(
            individual_supplement + min_(individual_federal, 0),
            couple_supplement + min_(couple_federal, 0),
        )
        p = parameters(period).gov.states.ca.cdss.capi.payment_standard_offset
        deemed_benefit = max_(federal + supplement - p.single, 0)
        deeming = (
            (person("is_ssi_spousal_deeming_applies_monthly", period) & ~joint)
            | unpaid_spouse
        ) & ~(medical_facility | separated)
        return select(
            [mixed, deeming],
            [mixed_benefit, deemed_benefit],
            default=benefit,
        )
