from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    entered_county_str,
)


class medicaid_medically_needy_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid medically needy income limit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.811",
        "https://www.ecfr.gov/current/title-42/section-435.602",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.limit.income
        state = person.household("state_code_str", period)
        # SSI financial responsibility rules (42 CFR 435.602): the unit is
        # the individual or the married couple, not the tax filing unit.
        is_couple = person("medicaid_medically_needy_uses_couple_standard", period)
        # Some states apply the one-person limit to a couple.
        same_limit = p.couple_uses_individual_limit[state].astype(bool)
        uses_couple_limit = is_couple & ~same_limit
        dollar_limit = where(uses_couple_limit, p.couple[state], p.individual[state])
        unit_size = where(uses_couple_limit, 2, 1)
        in_michigan = state == "MI"
        # MDHHS RFT 200/240 shelter areas and MCL 400.106(1)(b)(iii) FIP floor.
        # An annual period reads parameters on January 1, so the December 1, 2024
        # FIP increase ($363/$478) takes effect in calendar year 2025.
        if in_michigan.any() and p.mi.in_effect:
            county = person.household("county_str", period)
            shelter_areas = p.mi.shelter_areas
            areas = [shelter_areas[area] for area in shelter_areas]
            area_i_default = where(
                uses_couple_limit,
                shelter_areas.I.couple,
                shelter_areas.I.individual,
            )
            michigan_limit = select(
                [np.isin(county, area.counties) for area in areas],
                [
                    where(uses_couple_limit, area.couple, area.individual)
                    for area in areas
                ],
                default=area_i_default,
            )
            fip_standard = parameters(
                period
            ).gov.states.mi.mdhhs.fip.payment_standard.base
            # MCL 400.106(1)(b)(iii) sets the FIP minimum. With no matched
            # county, fall back to Shelter Area I (lowest Michigan PIL) floored
            # by the FIP payment standard.
            # Candidate: us-mi:medicaid-medically-needy-fip-floor
            michigan_limit = max_(michigan_limit, fip_standard.calc(unit_size))
            dollar_limit = where(in_michigan, michigan_limit, dollar_limit)
        state_group = person.household("state_group_str", period)
        in_ct = state == "CT"
        tfa_rate = p.ct.temporary_family_assistance_rate
        if in_ct.any() and tfa_rate > 0:
            # January 1 still uses the standard set the previous March.
            tfa = parameters(period).gov.states.ct.dss.tfa.payment
            prior_fpg = fpg(unit_size, state_group, period, parameters, year_lag=1)
            monthly_fpg = prior_fpg / MONTHS_IN_YEAR
            need = np.ceil(np.round(tfa.need_standard_rate * monthly_fpg, 4))
            payment = np.ceil(np.round(tfa.payment_standard_rate * need, 4))
            ct_limit = np.ceil(np.round(tfa_rate * payment, 4))
            dollar_limit = where(in_ct, ct_limit, dollar_limit)
        unit_fpg = fpg(unit_size, state_group, period, parameters)
        ssi = parameters(period).gov.ssa.ssi.amount
        fbr = where(uses_couple_limit, ssi.couple, ssi.individual)
        fpg_rate = p.fpg_rate[state]
        ssi_rate = p.ssi_rate[state]
        fpg_limit = fpg_rate * unit_fpg
        share = p.dc.individual_share_of_couple_limit
        uses_share = (state == "DC") & (share > 0) & ~uses_couple_limit
        if uses_share.any():
            couple_fpg = fpg(2, state_group, period, parameters)
            fpg_limit = where(uses_share, share * fpg_rate * couple_fpg, fpg_limit)
        # Some states publish the monthly level in whole dollars. Fix the
        # monthly amount at cent precision first, so floating-point noise
        # cannot move an exact whole dollar (as in medicaid_income_level).
        fpg_monthly = np.round(fpg_limit / MONTHS_IN_YEAR, 2)
        # Illinois rounds to the nearest dollar before 2025, then drops the cents.
        in_il = state == "IL"
        rounds_down = in_il & p.il.rounds_down_monthly
        # Half a dollar rounds up ($1,132.50 to $1,133 in 2022); np.round
        # would round it to the even dollar.
        rounds_to_nearest = in_il & p.il.rounds_to_nearest_monthly
        fpg_limit = select(
            [
                p.rounds_up_monthly[state].astype(bool),
                rounds_down,
                rounds_to_nearest,
            ],
            [
                np.ceil(fpg_monthly) * MONTHS_IN_YEAR,
                np.floor(fpg_monthly) * MONTHS_IN_YEAR,
                np.floor(fpg_monthly + 0.5) * MONTHS_IN_YEAR,
            ],
            default=fpg_limit,
        )
        annual_limit = dollar_limit * MONTHS_IN_YEAR
        in_va = state == "VA"
        if in_va.any():
            july = period.first_month.offset(6, "month")
            va = parameters(july).gov.states.va.dmas.medicaid
            if va.medically_needy_income_limit.group3 > 0:
                county = entered_county_str(person.household, period)
                group = person.household("va_medicaid_lifc_locality_group", period)
                groups = group.possible_values
                # Group I also fills missing entries, including when another
                # household supplies a group. Recover each such row by county.
                default = group == groups.GROUP_I
                localities = va.lifc.localities
                first = default & np.isin(county, localities.group1)
                second = (group == groups.GROUP_II) | (
                    default & np.isin(county, localities.group2)
                )
                third = (group == groups.GROUP_III) | (
                    default & np.isin(county, localities.group3)
                )
                # M1330.300 A uses six months. Keep the statewide amount for
                # any half-year or unit without a locality standard.
                va_limit = np.zeros(person.count)
                for month in (period.first_month, july):
                    limits = parameters(
                        month
                    ).gov.states.va.dmas.medicaid.medically_needy_income_limit
                    half = select(
                        [first, second, third],
                        [
                            where(
                                uses_couple_limit, limits.group1_couple, limits.group1
                            ),
                            where(
                                uses_couple_limit, limits.group2_couple, limits.group2
                            ),
                            where(
                                uses_couple_limit, limits.group3_couple, limits.group3
                            ),
                        ],
                        default=0,
                    )
                    va_limit += where(half > 0, half, annual_limit / 2)
                annual_limit = where(in_va, va_limit, annual_limit)
        return select(
            [fpg_rate > 0, ssi_rate > 0],
            [
                fpg_limit,
                ssi_rate * fbr * MONTHS_IN_YEAR,
            ],
            default=annual_limit,
        )
