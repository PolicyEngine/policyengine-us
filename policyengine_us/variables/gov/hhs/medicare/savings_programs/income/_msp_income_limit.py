from policyengine_us.model_api import *

# Up to this much a month, twelve stored months are less than a quarter of a cent off.
HALF_CENT_PRECISION_LIMIT = 4_096


def msp_annual_fpg(
    person: Population, period: Period, parameters: ParameterNode
) -> ArrayLike:
    # MSP uses individual (1 person) or couple (2 persons) FPG,
    # not the full SPM unit size.
    # Note: These are raw FPL values. Published limits are $20 higher
    # because we apply the $20 exclusion to income (msp_countable_income)
    # rather than adding it to the threshold.
    tests_as_couple = person("msp_tests_as_couple", period)
    state_group = person.household("state_group_str", period)
    p = parameters(period).gov.hhs.fpg
    individual_fpg = p.first_person[state_group]
    couple_fpg = individual_fpg + p.additional_person[state_group]
    return where(tests_as_couple, couple_fpg, individual_fpg)


def msp_annual_income(person: Population, period: Period) -> ArrayLike:
    # Countable income for the year. It is a whole number of half cents, because
    # half of earnings count. The stored month is less than a quarter of a cent off
    # over twelve months, up to $4,096 a month, so the nearest half cent is exact.
    # Some states' limits for couples are higher. Up to $8,192 a month the total is
    # less than half a cent off, so take the nearest cent there.
    monthly = person("msp_countable_income", period).astype(float)
    yearly = monthly * MONTHS_IN_YEAR
    return where(
        monthly <= HALF_CENT_PRECISION_LIMIT,
        np.round(yearly * 200) / 200,
        np.round(yearly, 2),
    )


def msp_annual_income_limit(
    person: Population, period: Period, fpl_limit: ArrayLike
) -> ArrayLike:
    # A twelfth of the guideline is rarely a whole number of cents, so the stored
    # month can sit above or below the limit it stands for. Compare whole years.
    # Twelve stored months give the year's guideline to the cent. A guideline that
    # somebody entered stands.
    stored = person("msp_fpg", period).astype(float) * MONTHS_IN_YEAR
    guideline = np.round(stored, 2)
    # 1.35 has no exact binary form. Rounding makes equal amounts compare equal.
    return np.round(guideline * fpl_limit, 6)
