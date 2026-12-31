from policyengine_us.model_api import *


class ne_adc_qualifying_child_care_expenses(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    label = "Qualifying monthly out-of-pocket child care costs for Nebraska ADC"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Enter only the family's verified payment necessary for work, education "
        "or training, within the agency limit, when subsidy is unavailable or "
        "declined. A general child care bill does not establish these facts."
    )
    reference = (
        "https://dhhs.ne.gov/Documents/Title-468-Complete.pdf#page=54",
        "https://dhhs.ne.gov/Documents/Title-468-Complete.pdf#page=112",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=24",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=35",
    )

    def formula(spm_unit, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0


def net_after_care(spm_unit, period, gross, rate):
    # 468 NAC 3-001(A)(iii) and (B)(iii). Recover the unit's cents
    # before the disregard. Do not round the resulting fractional cents.
    if period.start.year < 2017:
        return gross * (1 - rate)
    care = spm_unit("ne_adc_qualifying_child_care_expenses", period)
    gross_cents = np.rint(gross.astype(np.float64) * 100)
    care_cents = np.rint(max_(care, 0).astype(np.float64) * 100)
    net = max_(gross_cents * (1 - rate) - care_cents, 0) / 100
    return where(care_cents > 0, net, gross * (1 - rate))


class ne_adc_countable_earned_income(Variable):
    dtype = np.float64
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC countable earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726"
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.adc.income.earned_income_disregard
        gross_earned = spm_unit("ne_adc_gross_earned_income", period)
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        # Per Neb. Rev. Stat. 68-1726(3)(a):
        # Applicants disregard 20% for the entry test. Approved applicants
        # and ongoing recipients disregard 50% for payment under LB607.
        disregard_rate = where(is_enrolled, p.ongoing, p.initial)
        return net_after_care(spm_unit, period, gross_earned, disregard_rate)
