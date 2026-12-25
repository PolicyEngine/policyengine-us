from policyengine_us.model_api import *


# Amounts are stored in single precision, so an exact dollar can land a few
# storage steps below it. The allowance stays under a cent.
MAX_STORAGE_STEPS = 4
MAX_STORAGE_ERROR = 0.005


def _support_paid(spm_unit, period):
    # Child or spousal support that a household member pays lowers the income
    # used for the grant, not for the income test (400-19-110-20, step 6).
    person = spm_unit.members
    paid = add(person, period, ["child_support_expense", "alimony_expense"])
    ssi = person("nd_tanf_receives_ssi", period)
    return spm_unit.sum(where(ssi, 0, max_(paid, 0)))


def _payment(spm_unit, period, parameters, child_care=0):
    minimum = parameters(period).gov.states.nd.dhs.tanf.benefit.minimum
    standard = spm_unit("nd_tanf_standard_of_need", period)
    income = spm_unit("nd_tanf_countable_income", period).astype(np.float64)
    expenses = _support_paid(spm_unit, period) + child_care
    grant = standard - max_(income - expenses, 0)
    steps = MAX_STORAGE_STEPS * np.spacing(standard).astype(np.float64)
    payment = np.floor(grant + min_(steps, MAX_STORAGE_ERROR))
    return where(payment >= minimum, payment, 0)


class nd_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota Temporary Assistance for Needy Families"
    unit = USD
    definition_period = MONTH
    reference = (
        # N.D.A.C. 75-02-01.2-42, -43, -51(2)(g) and -53, PDF pages 31, 37, 39
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=31",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_20.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_05.htm",
    )
    defined_for = "nd_tanf_eligible"

    def formula(spm_unit, period, parameters):
        return _payment(spm_unit, period, parameters)

    def formula_2026_04_01(spm_unit, period, parameters):
        # The care cost lowers the income used for the grant, not for the
        # income test, and only when CCAP pays no part of it.
        expenses = max_(spm_unit("nd_tanf_work_child_care_expenses", period), 0)
        no_ccap = spm_unit("nd_ccap", period) <= 0
        return _payment(spm_unit, period, parameters, where(no_ccap, expenses, 0))
