"""Michigan care budgets before the eligibility gate and SSA rounding."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ssp.mi_ssp_living_arrangement import (
    MISSPLivingArrangement,
)


def has_care_cutoff(category):
    return (
        (category == MISSPLivingArrangement.DOMICILIARY_CARE)
        | (category == MISSPLivingArrangement.PERSONAL_CARE)
        | (category == MISSPLivingArrangement.HOME_FOR_AGED)
    )


def couple_standard(category, period, parameters):
    """Return the monthly state payment to both spouses together."""
    p = parameters(period).gov.states.mi.mdhhs.ssp.payment
    ssi = parameters(period).gov.ssa.ssi.amount
    # RFT 248: in care, a couple's total with SSI is twice a single person's.
    # Round to the published cents, since 179.30 has no exact binary value.
    care = np.round(2 * (ssi.individual + p.individual[category]) - ssi.couple, 2)
    return where(has_care_cutoff(category), care, p.couple[category])


def care_balance(person, period, individual, couple):
    """Return the remaining state standard, including a shortfall at exhaustion."""
    category = person("mi_ssp_payment_category", period)
    spouse = _ssi_spouse_index(person, period.this_year)
    other = max_(spouse, 0)
    # SI 02005.030 A and G.1 require two SSI-eligible spouses.
    eligible = person("is_ssi_eligible", period)
    joint = (
        person("ssi_couple_computation_applies", period)
        & (spouse >= 0)
        & eligible
        & eligible[other]
        & has_care_cutoff(category[other])
    )
    # SI 02005.030 G.1: Michigan publishes no mixed care rate. Average
    # the individual rates. Federal income is already split per spouse.
    joint_rate = where(
        category == category[other], couple / 2, (individual + individual[other]) / 2
    )
    standard = where(joint, joint_rate, individual)
    uncapped = person("uncapped_ssi", period)
    federal_balance = where(joint, (uncapped + uncapped[other]) / 2, uncapped)
    balance = standard + min_(0, federal_balance)

    # SI 01320.430 C-D: compare the two state budgets before taking
    # the lesser payment. Federal uncapped SSI already combines the two
    # federal budgets and cannot tell us which state standard to use.
    deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
    if np.any(deeming):
        own = person("uncapped_ssi_without_spousal_deeming", period)
        federal = person("ssi_amount_if_eligible", period)
        income = person("ssi_countable_income_monthly", period)
        deemed = max_(couple, individual) - max_(0, income - federal)
        balance = where(deeming, min_(individual + min_(0, own), deemed), balance)
    return balance
