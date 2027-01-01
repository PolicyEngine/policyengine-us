from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.marginal_tax_rate_helpers import (
    user_set_variables,
)


class ct_ssp_shelter_allowance(Variable):
    value_type = float
    entity = Person
    label = "Connecticut SSP shelter allowance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm4--treatment-of-assets-standards-and-assistance/4520_15.doc?rev=f8ceadf9f42c442dba1683b42b5bbfbc",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm4--treatment-of-assets-standards-and-assistance/4520_05p.doc?rev=bf1a6b3018e149bf96dd3f4f52e5d822",
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Fact-Sheets-and-Issue-Briefs/Fact-Sheets/AgedBlindDiabledFactSheet.pdf#page=2",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/fact-sheets-and-issue-briefs/fact-sheets/dss-program-standards-chart-effective-010126.pdf#page=1",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
    )

    def formula_2005_01_01(person, period, parameters):
        # Boarding home shelter is understated: real need uses the
        # facility's per diem rate (committee-set, varies by facility),
        # not the $0 in the parameter table.  Modeling the facility
        # rate requires a per-facility input variable.
        p = parameters(period).gov.states.ct.dss.ssp
        arrangement = person("ct_ssp_living_arrangement", period)
        rent = person("rent", period)
        year = period.this_year
        spouse = _ssi_spouse_index(person, year)
        spouse_row = max_(spouse, 0)
        # Age order can pair a filer with an adult child. A nonmarried
        # return contradicts that pairing within the same tax unit only.
        # Only a supplied status is evidence independent of age order.
        # Computing it would also require historical federal tax rules.
        cohabiting_spouse = spouse >= 0
        if "filing_status" in user_set_variables(person.simulation, year):
            tax_unit = person.tax_unit
            tax_id = tax_unit.reference_entity.members_entity_id
            status = tax_unit("filing_status", year)
            married_return = (status == status.possible_values.JOINT) | (
                status == status.possible_values.SEPARATE
            )
            cohabiting_spouse = (spouse >= 0) & (
                (tax_id != tax_id[spouse_row]) | married_return
            )

        obligation = person("ct_ssp_monthly_mortgage_obligation", period)
        reported = obligation != -1
        adult = person("is_adult", year)
        spm_unit = person.spm_unit
        adults = spm_unit("spm_unit_count_adults", year)
        spm_unit_id = spm_unit.reference_entity.members_entity_id
        spouses_in_same_unit = (
            cohabiting_spouse
            & adult[spouse_row]
            & (spm_unit_id == spm_unit_id[spouse_row])
        )
        # Estimate from the annual total for a sole adult or two adult spouses.
        # Monthly reports replace the unit estimate for that month.
        identifiable_payer = (adults == 1) | ((adults == 2) & spouses_in_same_unit)
        annual_mortgage = max_(spm_unit("mortgage_payments", year), 0)
        max_allowance = p.shelter_allowance[arrangement]
        at_home = max_allowance > 0
        adults_at_home = spm_unit.sum(adult & at_home)
        annual_share = where(
            adult & at_home & identifiable_payer & ~spm_unit.any(reported),
            annual_mortgage / (MONTHS_IN_YEAR * max_(adults_at_home, 1)),
            0,
        )
        mortgage_share = where(reported, max_(obligation, 0), annual_share)
        shelter_cost = rent + mortgage_share

        # UPM 4520.15 C.2 gives Level 2 to whoever shares a bathroom or
        # kitchen "with another individual", relatives included. Where
        # everybody pays a rent of their own, the home can be commercial
        # housing, which keeps Level 1 (C.1.a(1)). ct_ssp_lives_with_others
        # settles that case through the living arrangement.
        household = person.household
        shares_home = (household.sum(at_home) > 1) & household.any(
            at_home & (rent <= 0)
        )
        max_allowance = where(
            shares_home,
            min_(max_allowance, p.shelter_allowance.COMMUNITY_SHARED),
            max_allowance,
        )
        # DSS P-4520.05 divides the couple's costs equally when alone
        # or when sharing a home without determined individual shares.
        joint = person("ct_ssp_joint_shelter_obligation", period)
        # A rent or mortgage that stands on one spouse does not say who owes
        # it, unless a monthly mortgage amount is reported for either spouse.
        one_payer = ((rent > 0) != (rent[spouse_row] > 0)) | (
            (mortgage_share > 0) != (mortgage_share[spouse_row] > 0)
        )
        shares_unknown = one_payer & ~reported & ~reported[spouse_row]
        split_costs = (
            cohabiting_spouse
            & (max_allowance > 0)
            & (max_allowance[spouse_row] > 0)
            & (
                (household.sum(at_home) == 2)
                | joint
                | joint[spouse_row]
                | shares_unknown
            )
        )
        shelter_cost = where(
            split_costs,
            (shelter_cost + shelter_cost[spouse_row]) / 2,
            shelter_cost,
        )
        max_allowance = where(
            cohabiting_spouse & (max_allowance[spouse_row] > 0),
            min_(max_allowance, p.married_shelter_cap),
            max_allowance,
        )
        return min_(shelter_cost, max_allowance)
