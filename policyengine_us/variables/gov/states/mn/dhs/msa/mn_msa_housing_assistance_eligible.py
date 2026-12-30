from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


class mn_msa_housing_assistance_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Supplemental Aid housing allowance conditions met"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/laws/2017/1/6/#laws.2.20.0",
        "https://www.revisor.mn.gov/statutes/cite/256D.35#stat.256D.35.10",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128757",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128758",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128760",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128762",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=142766",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002324&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Tests the housing criteria before adding the allowance to the MSA "
        "standard. General MSA eligibility is tested separately against that "
        "standard. Supply the unit shelter expense and one qualifying pathway. A "
        "directly reported determination can override this calculation."
    )

    def formula_2017_01_01(person, period, parameters):
        basis = person("mn_msa_housing_basis", period)
        kind = basis.possible_values
        # 2017 first special session, chapter 6, article 2, section 20
        # delayed item (i) until July 2020, but not items (ii) and (iii).
        pathway = (basis == kind.INSTITUTION_EXIT) | (basis == kind.WAIVER_HOME)
        if period.start >= (2017, 7, 1):
            pathway = (
                pathway
                | (basis == kind.PERSONAL_CARE)
                | (basis == kind.WAIVER_PROVIDER_CONTROLLED)
            )
        if period.start >= (2020, 7, 1):
            pathway = pathway | (basis == kind.HOUSING_SUPPORT_EXIT)
        if period.start < (2019, 1, 1):
            pathway = pathway & ~person(
                "mn_msa_housing_voucher_requirement_unmet", period
            )
        if not np.any(pathway):
            return pathway

        p = parameters(period).gov.states.mn.dhs.msa
        housing = p.housing_assistance
        age = person("age_in_month", period)
        continuing = person("mn_msa_housing_continuing_at_65", period)
        age_ok = (age >= housing.minimum_age) & ((age < housing.age_limit) | continuing)

        # Subd. 5(g)(3) uses subd. 3(a) or (b) even for a shared home.
        # Calling the final payment category here would create a cycle.
        arrangement = person("ssi_federal_living_arrangement", period)
        facility = person("is_in_medicaid_facility", period.this_year) | (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        basis_of_eligibility = person(
            "is_ssi_aged_blind_disabled", period.this_year
        ) & person("is_citizen_or_legal_immigrant", period.this_year)
        couple = (
            _ssi_couple_total(
                person, period.this_year, (basis_of_eligibility & ~facility).astype(int)
            )
            == 2
        )
        amounts = p.assistance_standard.amount
        floor = where(
            couple, amounts.COUPLE_LIVING_ALONE, amounts.INDIVIDUAL_LIVING_ALONE
        )
        gross = person("mn_msa_gross_income", period)
        unit_gross = where(
            couple, _ssi_couple_total(person, period.this_year, gross), gross
        )
        costs = person("mn_msa_housing_shelter_costs", period)
        # Compare whole cents to the unrounded threshold. Exactly 40% fails.
        costs_cents = np.rint(costs.astype(np.float64) * 100)
        gross_cents = np.rint(max_(unit_gross, floor).astype(np.float64) * 100)
        shelter_needy = costs_cents > gross_cents * housing.shelter_share
        excluded = (
            facility
            | person("mn_msa_special_needs_excluded_setting", period)
            | person("mn_msa_housing_subsidy", period)
        )
        return pathway & age_ok & shelter_needy & ~excluded
