from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_gross_unearned_sources import (
    ssi_gross_unearned_sources,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_unearned_income_ssi_excludes import (
    spouse_unearned_income_ssi_excludes,
)


class ct_ssp_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Connecticut State Supplement to the Aged, Blind or Disabled"
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_319mm.htm#sec_17b-600",
        "https://www.cga.ct.gov/current/pub/chap_319s.htm#sec_17b-106",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm3---technical-eligibility-requirements-procedural-eligibility-requirements/3030_05.doc",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
        "https://portal.ct.gov/dss/knowledge-base/articles/cash-assistance/state-supplement-cash-assistance",
    )

    def formula(person, period, parameters):
        categorically_eligible = person("ct_ssp_categorically_eligible", period)
        resource_eligible = person("ct_ssp_resource_eligible", period)
        income_eligible = person("ct_ssp_income_eligible", period)

        # § 17b-600 covers people who receive SSI and people who, "except for
        # income, would be eligible" for it. UPM 3030.05 B.1 asks the second
        # group for "some other source of countable income in excess of the SSI
        # amount for which the individual would qualify", or for that much
        # income deemed to them. Someone who could receive SSI but does not is
        # in neither group.
        # § 17b-106(b) requires payment to facility residents who receive
        # Medicaid and SSI. The manual's budget for facility residents (UPM
        # 5030.15 C.1) also counts other income, so both groups apply to them.
        # Compare whole cents in double precision, so a fraction of a cent does
        # not decide whether SSI is payable.
        ssi_cents = np.round(np.asarray(person("ssi", period), dtype=np.float64) * 100)
        payable_ssi_cents = np.round(
            np.asarray(person("uncapped_ssi", period), dtype=np.float64) * 100
        )
        receives_ssi = ssi_cents > 0
        over_income_for_ssi = payable_ssi_cents <= 0

        # Test each source by itself, so a loss in one source does not cancel
        # a payment from another. Test the totals too, for income entered
        # without its source, and the deemed income that ct_ssp_gross_income
        # and ct_ssp_countable_income include.
        income = [
            *parameters(period).gov.ssa.ssi.income.sources.earned,
            *ssi_gross_unearned_sources(parameters, period),
            "ssi_earned_income",
            "ssi_gross_unearned_income",
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
        ]
        has_other_income = np.any(
            [person(source, period) > 0 for source in income], axis=0
        ) | (
            spouse_unearned_income_ssi_excludes(
                person, period, person("ssi_gross_unearned_income", period)
            )
            > 0
        )
        has_income_to_supplement = receives_ssi | (
            over_income_for_ssi & has_other_income
        )

        # NOTE: These rules cover every living arrangement, but the model
        # applies them only to facility residents
        # (PolicyEngine/policyengine-us#11529 covers the others).
        arrangement = person("ct_ssp_living_arrangement", period)
        in_facility = arrangement == arrangement.possible_values.MEDICAID_FACILITY
        return (
            categorically_eligible
            & resource_eligible
            & income_eligible
            & (~in_facility | has_income_to_supplement)
        )
