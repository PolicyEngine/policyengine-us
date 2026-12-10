from policyengine_us.model_api import *


class mo_ssp(Variable):
    value_type = float
    entity = Person
    label = "Missouri State Supplementary Payment"
    unit = USD
    definition_period = MONTH
    defined_for = "mo_ssp_eligible"
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.030",
        "https://revisor.mo.gov/main/OneSection.aspx?section=209.040",
        "https://www.sos.mo.gov/cmsimages/adrules/csr/current/13csr/13c40-2.pdf",
        "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0415-000-00/0415-005-00/",
        "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0415-000-00/0415-005-00/0415-005-05/",
        "https://dssmanuals.mo.gov/supplemental-nursing-care/0610-000-00/0610-025-00/",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/mo.html",
    )

    def formula(person, period, parameters):
        # We don't model the earned-income-limit-based "most beneficial of two
        # methods" Supplemental Aid to the Blind pathway from DSS Manual
        # 0715.010.10 at the moment; it only applies to the closed
        # 1973-conversion cohort.
        p = parameters(period).gov.states.mo.dss.ssp
        federal_ssi = person("ssi", period)
        sab_remainder = max_(p.sab.maximum_payment - federal_ssi, 0)
        sab_grant = where(
            (sab_remainder > 0) & (sab_remainder < 1),
            1,
            np.floor(sab_remainder + 0.5),
        )
        living_arrangement = person("mo_ssp_living_arrangement", period)
        categories = living_arrangement.possible_values
        snc = p.snc.max_grant
        snc_max_grant = select(
            [
                living_arrangement == categories.RCF_LEVEL_I,
                (living_arrangement == categories.RCF_LEVEL_II_OR_ALF)
                | (living_arrangement == categories.INTERMEDIATE_OR_SKILLED_NO_LOC),
                living_arrangement == categories.SNF_OR_ICF_NON_MEDICAID,
            ],
            [
                snc.rcf_level_i,
                snc.rcf_level_ii_or_alf,
                snc.snf_or_icf_non_medicaid,
            ],
            default=0,
        )
        facility_base_charge = person("mo_snc_facility_base_charge", period)
        countable_income = person("mo_snc_countable_income", period)
        # Subtract in cents so storage error cannot move a half-dollar tie.
        charge_cents = np.rint(facility_base_charge.astype(np.float64) * 100)
        income_cents = np.rint(countable_income.astype(np.float64) * 100)
        deficit_cents = max_(charge_cents - income_cents, 0)
        rounded_deficit = np.floor_divide(deficit_cents + 50, 100)
        snc_grant = min_(rounded_deficit, snc_max_grant)

        eligible_sab_grant = where(person("mo_sab_eligible", period), sab_grant, 0)
        eligible_snc_grant = where(person("mo_snc_eligible", period), snc_grant, 0)
        return max_(eligible_sab_grant, eligible_snc_grant) + person(
            "mo_ssp_personal_needs_allowance", period
        )
