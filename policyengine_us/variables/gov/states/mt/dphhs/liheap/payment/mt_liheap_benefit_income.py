from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.states.mt.dphhs.liheap.eligibility._application import (
    application_months,
    receives_tanf,
)


class mt_liheap_benefit_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Montana LIHEAP annual income for the benefit calculation"
    defined_for = StateCode.MT
    reference = (
        # PDF pages 32-33
        "https://dphhs.mt.gov/assets/hcsd/liheap/LIHEAPmanual.pdf#page=32",
        "https://rules.mt.gov/policy-library-documents/application/pdf/fa158b2cdbf766e585e1fbf5811523e0dff4e760111590ae75d0456ee81551ad#page=2",
        # PDF pages 28-30, 127, 129-131
        "https://web.archive.org/web/20261015032646/https://dphhs.mt.gov/assets/hcsd/liheap/LIHEAPmanual.pdf#page=28",
        # PDF pages 25-30, 125
        "https://web.archive.org/web/20260915040544/https://dphhs.mt.gov/assets/hcsd/liheap/LIHEAPmanual.pdf#page=25",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mt.dphhs.liheap.categorical
        categorical = spm_unit("mt_liheap_categorical_eligibility", period)
        # Other households, including SNAP categorical ones, use countable
        # income; for SNAP households it carries no premium deduction and
        # stands in for the SNAP case's gross monthly income.
        countable_income = spm_unit("mt_liheap_countable_income", period)
        person = spm_unit.members
        receives_ssi = person("mt_liheap_receives_ssi", period)
        standard = spm_unit.empty_array()
        for applies, application in application_months(spm_unit, period):
            prior = application.offset(-1)
            # The heating season beginning in October ends the following
            # year. Use SSI rates in effect at the start of that season.
            season_year = period.start.offset(
                int(application.start.month >= 10), "year"
            )
            ssi_date = season_year.offset(-int(p.ssi_year_lag), "year")
            p_ssi = parameters(ssi_date).gov.ssa.ssi.amount
            # Two SSI recipients who are spouses share the couple rate.
            recipients = _ssi_couple_total(person, prior.this_year, receives_ssi)
            monthly_ssi = spm_unit.sum(
                receives_ssi
                * where(
                    recipients > 1, p_ssi.couple / max_(recipients, 1), p_ssi.individual
                )
            )
            # Round the payment standard for the prior month's unit once,
            # then annualize it regardless of how many months TANF was paid.
            monthly_tanf = where(
                receives_tanf(spm_unit, prior, parameters),
                np.floor(spm_unit("mt_tanf_payment_standard", prior) + 0.5),
                0,
            )
            standard = where(applies, monthly_ssi + monthly_tanf, standard)
        return where(
            categorical == categorical.possible_values.SSI_TANF,
            MONTHS_IN_YEAR * standard,
            countable_income,
        )
